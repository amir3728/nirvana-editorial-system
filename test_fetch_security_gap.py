"""Regression for the former DNS validation/transport separation (offline)."""
import socket
import unittest
from unittest.mock import patch
import editorial as e
import safe_fetch as f

class FetchDNSRegression(unittest.TestCase):
    def test_editorial_fetch_passes_validated_ip_to_transport(self):
        public=[(socket.AF_INET,socket.SOCK_STREAM,6,'',('93.184.216.34',443))]
        private=[(socket.AF_INET,socket.SOCK_STREAM,6,'',('127.0.0.1',443))]
        destinations=[]
        class Response:
            status=200; headers={}
            def read(self,n): return b'simulated data'
        class Connection:
            def __init__(self,host,address,timeout,context): destinations.append((host,address[-1]))
            def request(self,*args,**kwargs): pass
            def getresponse(self): return Response()
            def close(self): pass
        with patch.object(f.socket,'getaddrinfo',side_effect=[public,private]) as dns,patch.object(f,'_PinnedHTTPSConnection',Connection):
            _,body,_=e.fetch_public('https://example.invalid/resource')
        self.assertEqual(dns.call_count,1)
        self.assertEqual(destinations,[('example.invalid',('93.184.216.34',443))])
        self.assertEqual(body,'simulated data')

    def test_unexpected_transport_setup_error_fails_closed(self):
        with patch.object(e,'fetch_pinned',side_effect=OSError('private diagnostic detail')):
            with self.assertRaises(e.Stop) as error: e.fetch_public('https://example.invalid/')
        self.assertNotIn('private diagnostic detail',str(error.exception))

    def test_invalid_destination_maps_to_editorial_stop(self):
        with patch.object(f.socket,'getaddrinfo',return_value=[(socket.AF_INET,socket.SOCK_STREAM,6,'',('127.0.0.1',443))]):
            with self.assertRaises(e.Stop): e.fetch_public('https://example.invalid/')

if __name__=='__main__': unittest.main()
