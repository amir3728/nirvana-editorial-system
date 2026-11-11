"""Loopback-only TLS integration tests with temporary, fictitious certificates."""
import http.server
import shutil
import socket
import ssl
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
import safe_fetch as f

@unittest.skipUnless(shutil.which('openssl'), 'openssl is needed for the ephemeral test certificate')
class TLSIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.cert=str(Path(cls.tmp.name)/'cert.pem'); key=str(Path(cls.tmp.name)/'key.pem')
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1',
            '-subj','/CN=approved.test','-addext','subjectAltName=DNS:approved.test',
            '-keyout',key,'-out',cls.cert],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200); self.end_headers(); self.wfile.write(self.headers['Host'].encode())
            def log_message(self,*_): pass
        class Server(http.server.ThreadingHTTPServer):
            def handle_error(self,*_): pass
        cls.server=Server(('127.0.0.1',0),Handler)
        server_context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); server_context.load_cert_chain(cls.cert,key)
        cls.server.socket=server_context.wrap_socket(cls.server.socket,server_side=True)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True); cls.thread.start()
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.server.server_close(); cls.thread.join(); cls.tmp.cleanup()
    def run_fetch(self,host,trust):
        context=ssl.create_default_context(cafile=self.cert) if trust else ssl.create_default_context()
        address=(socket.AF_INET,socket.SOCK_STREAM,0,('127.0.0.1',self.server.server_port))
        # Only this integration fixture overrides destination vetting to use a
        # loopback server. Production _target never allows loopback.
        with patch.object(f,'_target',return_value=(host,'/',address)),patch.object(f.ssl,'create_default_context',return_value=context):
            return f.fetch('https://'+host+'/')
    def test_trusted_matching_certificate_and_host_header(self):
        _,body,_=self.run_fetch('approved.test',True)
        self.assertEqual(body,'approved.test')
    def test_trusted_but_wrong_hostname_is_rejected(self):
        with self.assertRaises(f.FetchError): self.run_fetch('wrong.test',True)
    def test_untrusted_certificate_is_rejected(self):
        with self.assertRaises(f.FetchError): self.run_fetch('approved.test',False)

if __name__=='__main__': unittest.main()
