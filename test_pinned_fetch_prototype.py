"""Offline unit tests for the experimental direct HTTPS fetcher."""
import socket
import unittest
from unittest.mock import patch
import safe_fetch as f

PUBLIC=[(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('93.184.216.34',443))]
PRIVATE=[(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('127.0.0.1',443))]

class TargetTests(unittest.TestCase):
    def test_public_address_and_path(self):
        with patch.object(f.socket,'getaddrinfo',return_value=PUBLIC):
            host,path,address=f._target('https://example.test/a?q=1#ignored')
        self.assertEqual((host,path),('example.test','/a?q=1'))
        self.assertEqual(address[-1],('93.184.216.34',443))

    def test_invalid_and_mixed_answers_fail_closed(self):
        for answer in ([], PRIVATE, PUBLIC+PRIVATE,
                       [(socket.AF_INET,socket.SOCK_STREAM,6,'',('224.0.0.1',443))],
                       [(socket.AF_INET6,socket.SOCK_STREAM,6,'',('::ffff:8.8.8.8',443,0,0))]):
            with self.subTest(answer=answer), patch.object(f.socket,'getaddrinfo',return_value=answer):
                with self.assertRaises(f.FetchError): f._target('https://example.test/')
        for url in ('http://example.test/', 'https://u:p@example.test/',
                    'https://example.test:444/', 'https://example.test/ bad',
                    'https://example.test\\@internal/', 'https://[fe80::1%25eth0]/'):
            with self.subTest(url=url), self.assertRaises(f.FetchError): f._target(url)

    def test_failed_resolution_is_closed(self):
        with patch.object(f.socket,'getaddrinfo',side_effect=OSError), self.assertRaises(f.FetchError):
            f._target('https://example.test/')

class ConnectionTests(unittest.TestCase):
    def test_connection_uses_numeric_destination_and_original_tls_hostname(self):
        class Sock:
            closed=False
            def settimeout(self,value): self.timeout=value
            def connect(self,address): self.address=address
            def close(self): self.closed=True
        class Context:
            def wrap_socket(self,sock,server_hostname):
                self.hostname=server_hostname; return sock
        sock=Sock(); ctx=Context()
        with patch.object(f.socket,'socket',return_value=sock):
            conn=f._PinnedHTTPSConnection('example.test',(socket.AF_INET,socket.SOCK_STREAM,6,('93.184.216.34',443)),5,ctx)
            conn.connect()
        self.assertEqual(sock.address,('93.184.216.34',443))
        self.assertEqual(ctx.hostname,'example.test')
        self.assertEqual(sock.timeout,5)

    def test_tls_failure_closes_socket(self):
        class Sock:
            closed=False
            def settimeout(self,_): pass
            def connect(self,_): pass
            def close(self): self.closed=True
        class Context:
            def wrap_socket(self,*args,**kwargs): raise OSError('TLS failed')
        sock=Sock()
        with patch.object(f.socket,'socket',return_value=sock):
            conn=f._PinnedHTTPSConnection('example.test',(socket.AF_INET,socket.SOCK_STREAM,6,('93.184.216.34',443)),5,Context())
            with self.assertRaises(OSError): conn.connect()
        self.assertTrue(sock.closed)

class FetchTests(unittest.TestCase):
    def test_redirect_is_resolved_and_vetted_before_next_connection(self):
        created=[]
        class Response:
            status=302; headers={}
            def getheader(self,name): return 'https://private.test/'
        class Conn:
            def __init__(self,*args): created.append(args)
            def request(self,*args,**kwargs): pass
            def getresponse(self): return Response()
            def close(self): pass
        with patch.object(f.socket,'getaddrinfo',side_effect=[PUBLIC,PRIVATE]), patch.object(f,'_PinnedHTTPSConnection',Conn):
            with self.assertRaises(f.FetchError): f.fetch('https://public.test/')
        self.assertEqual(len(created),1)

    def test_rebinding_cannot_change_the_pinned_destination(self):
        received=[]
        class Response:
            status=200; headers={}
            def read(self,n): return b'ok'
        class Conn:
            def __init__(self,host,address,timeout,context): received.append((host,address))
            def request(self,*args,**kwargs): pass
            def getresponse(self): return Response()
            def close(self): pass
        with patch.object(f.socket,'getaddrinfo',side_effect=[PUBLIC,PRIVATE]) as dns,patch.object(f,'_PinnedHTTPSConnection',Conn):
            self.assertEqual(f.fetch('https://public.test/')[1],'ok')
        self.assertEqual(dns.call_count,1)
        self.assertEqual(received[0][1][-1],('93.184.216.34',443))

    def test_global_ipv6_address(self):
        answer=[(socket.AF_INET6,socket.SOCK_STREAM,6,'',('2606:4700:4700::1111',443,0,0))]
        with patch.object(f.socket,'getaddrinfo',return_value=answer):
            self.assertEqual(f._target('https://example.test/')[2][-1],('2606:4700:4700::1111',443,0,0))

    def test_success_and_fragment(self):
        class Response:
            status=200; headers={'Content-Type':'text/html'}
            def read(self,n): self.limit=n; return b'hello'
        class Conn:
            def __init__(self,*args): pass
            def request(self,method,path,headers): self.path=path
            def getresponse(self): return Response()
            def close(self): pass
        with patch.object(f.socket,'getaddrinfo',return_value=PUBLIC),patch.object(f,'_PinnedHTTPSConnection',Conn):
            url,body,headers=f.fetch('https://example.test/x#part',limit=10)
        self.assertEqual(body,'hello'); self.assertEqual(headers['Content-Type'],'text/html')

    def test_redirect_limit_and_http_error(self):
        class Response:
            headers={}
            def getheader(self,name): return '/next'
            def read(self,n): return b''
        class Conn:
            status=302
            def __init__(self,*args): pass
            def request(self,*args,**kwargs): pass
            def getresponse(self):
                r=Response(); r.status=self.status; return r
            def close(self): pass
        with patch.object(f.socket,'getaddrinfo',return_value=PUBLIC),patch.object(f,'_PinnedHTTPSConnection',Conn):
            with self.assertRaises(f.FetchError): f.fetch('https://example.test/',max_redirects=1)
            Conn.status=500
            with self.assertRaises(f.FetchError): f.fetch('https://example.test/')

    def test_invalid_limits(self):
        for limit in (0,-1,True,1000001,'10'):
            with self.subTest(limit=limit),self.assertRaises(f.FetchError): f.fetch('https://example.test/',limit=limit)

if __name__ == '__main__': unittest.main()
