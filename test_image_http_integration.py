"""End-to-end HTTP contract tests against a local fake, never a real WordPress site."""
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch
from urllib.parse import urlsplit

import editorial as e
import editorial_images as images


class FakeWP(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def respond(self, value, status=200):
        body=json.dumps(value).encode()
        self.send_response(status)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        route=urlsplit(self.path).path
        if route=='/posts/5': return self.respond(self.server.post)
        if route=='/media/99': return self.respond(self.server.media)
        self.respond({},404)

    def do_POST(self):
        route=urlsplit(self.path).path
        body=self.rfile.read(int(self.headers.get('Content-Length','0')))
        self.server.calls.append(('POST',route))
        if route=='/media':
            self.server.upload_bytes=body
            self.server.upload_content_type=self.headers.get('Content-Type')
            self.server.upload_disposition=self.headers.get('Content-Disposition')
            self.server.media={'id':99,'post':5,'source_url':'https://nirvanaport.com/wp-content/uploads/2026/11/test.webp','mime_type':'image/webp','alt_text':''}
            return self.respond(self.server.media)
        data=json.loads(body)
        if route=='/media/99':
            self.server.media['alt_text']='wrong' if self.server.corrupt_alt else data['alt_text']
            return self.respond(self.server.media)
        if route=='/posts':
            self.server.post={'id':5,'author':4,'status':'draft','title':{'raw':data['title']},
                'content':{'raw':data['content']},'excerpt':{'raw':data['excerpt']},
                'slug':data['slug'],'featured_media':0,'categories':[],'tags':[]}
            return self.respond({'id':5})
        if route=='/posts/5':
            if 'content' in data: self.server.post['content']['raw']=data['content']
            if 'title' in data: self.server.post['title']['raw']=data['title']
            return self.respond(self.server.post)
        self.respond({},404)

    def do_DELETE(self):
        self.server.calls.append(('DELETE',urlsplit(self.path).path))
        if self.path=='/media/99?force=true':
            self.server.media=None
            return self.respond({'deleted':True})
        self.respond({},404)


class LocalHTTPImageTests(unittest.TestCase):
    def setUp(self):
        self.server=ThreadingHTTPServer(('127.0.0.1',0),FakeWP)
        self.server.calls=[];self.server.corrupt_alt=False;self.server.media=None;self.server.post=None
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.content='<p>Intro.</p><h2>Joint</h2><p>Visible grout between neighboring tile edges.</p><h2>References</h2><p>'+e.SOURCE_NOTE+'</p><!-- '+e.MARKER+' -->'
        pos=self.content.index('</p>',self.content.index('<h2>Joint</h2>'))+4
        self.candidate={'target':{'insert_at':pos},'webp':b'fake-local-only-webp','width':1200,'height':800,
            'alt':'Grout between adjacent tiles','candidate':{'artist':'A Photographer',
            'page':'https://commons.wikimedia.org/wiki/File:Tile.jpg','license_name':'CC0','license_url':images.CC0}}
        self.polished={'title':'Tile guide','seo_title':'Tile guide','primary_keyword':'tile guide','meta_description':'Summary','slug':'tile-guide'}

    def run_create(self):
        with patch.object(e,'WP','http://127.0.0.1:'+str(self.server.server_port)), \
             patch.dict(e.os.environ,{'WORDPRESS_USERNAME':'local','WORDPRESS_APP_PASSWORD':'local'}), \
             patch.object(e,'set_and_verify_rankmath'),patch.object(e,'read_rankmath',return_value=e.seo_values(self.polished)), \
             patch.object(e,'wait_for_review') as review:
            e.create_review_draft(self.polished,self.content,4,self.candidate)
            return review.call_count

    def test_held_upload_readback_and_release_over_real_http(self):
        self.assertEqual(self.run_create(),1)
        self.assertEqual(self.server.upload_bytes,self.candidate['webp'])
        self.assertEqual(self.server.upload_content_type,'image/webp')
        self.assertIn('.webp',self.server.upload_disposition)
        self.assertEqual(self.server.media['alt_text'],self.candidate['alt'])
        self.assertEqual(self.server.post['title']['raw'],'Tile guide')
        self.assertEqual(self.server.post['status'],'draft')
        self.assertIn('<figure',self.server.post['content']['raw'])
        self.assertEqual(self.server.calls,[('POST','/posts'),('POST','/media'),('POST','/media/99'),('POST','/posts/5'),('POST','/posts/5')])

    def test_bad_media_readback_removes_media_and_keeps_draft_held(self):
        self.server.corrupt_alt=True
        with self.assertRaises(e.Stop):self.run_create()
        self.assertIsNone(self.server.media)
        self.assertTrue(self.server.post['title']['raw'].startswith(e.HOLD))
        self.assertEqual(self.server.post['content']['raw'],self.content+'\n'+e.SEO_MARKER)
        self.assertIn(('DELETE','/media/99'),self.server.calls)

if __name__=='__main__': unittest.main()
