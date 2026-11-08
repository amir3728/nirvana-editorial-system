"""Deterministic, offline reproduction of a DNS validation/connection gap.

This test models an independently resolving HTTP transport; it never contacts a
network or private address. A passing test demonstrates the gap, not safety.
"""
import socket
import unittest
from unittest.mock import patch
from urllib.parse import urlparse

import editorial as e

class FetchDNSGap(unittest.TestCase):
    def test_public_dns_check_does_not_pin_connection_destination(self):
        public = [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('93.184.216.34',443))]
        private = [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('127.0.0.1',443))]
        observed=[]
        class Response:
            headers={}
            def __enter__(self): return self
            def __exit__(self,*args): return False
            def geturl(self): return 'https://example.invalid/resource'
            def read(self,n): return b'simulated data'
        class Opener:
            def open(self,req,timeout):
                # Model a transport that independently resolves the request host.
                # No actual connection occurs; the observed address is synthetic.
                observed.append(socket.getaddrinfo(urlparse(req.full_url).hostname,443,type=socket.SOCK_STREAM)[0][4][0])
                return Response()
        with patch.object(e.socket,'getaddrinfo',side_effect=[public,private,public]),patch.object(e,'build_opener',return_value=Opener()):
            _,body,_=e.fetch_public('https://example.invalid/resource')
        self.assertEqual(observed,['127.0.0.1'])
        self.assertEqual(body,'simulated data')

if __name__=='__main__':
    unittest.main()
