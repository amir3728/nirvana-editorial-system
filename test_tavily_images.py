import json, unittest
from tavily_images import search, candidates, SearchError, HOST

class Response:
    def __init__(self,status=200,body=b'{}'): self.status=status; self.body=body
    def read(self,n): return self.body[:n]
class Conn:
    def __init__(self,status=200,body=b'{}'): self.res=Response(status,body); self.closed=False; self.sent=None
    def request(self,*args,**kwargs): self.sent=(args,kwargs)
    def getresponse(self): return self.res
    def close(self): self.closed=True
class TavilyTests(unittest.TestCase):
    def test_request_is_fixed_host_bounded_and_does_not_fetch_sources(self):
        obj={'images':['https://orphan.test/o.jpg'],'results':[{'url':'https://site.test/page','title':'Page','images':['https://img.test/a.jpg', {'url':'https://img.test/b.jpg','description':'Tile'}]}]}
        c=Conn(body=json.dumps(obj).encode()); rows=search('tile room','private-key',lambda h,timeout: (self.assertEqual(h,HOST) or c))
        self.assertEqual(len(rows),2);self.assertEqual(rows[1]['source_url'],'https://site.test/page')
        self.assertTrue(all(r['rights_status']=='unverified' for r in rows)); self.assertTrue(c.closed)
        self.assertEqual(c.sent[0],('POST','/search'));self.assertEqual(c.sent[1]['headers']['Authorization'],'Bearer private-key')
        payload=json.loads(c.sent[1]['body']);self.assertEqual(payload['search_depth'],'basic');self.assertTrue(payload['include_images'])
    def test_web_research_has_no_image_or_unsafe_links(self):
        body={'results':[{'url':'https://valid.test/a','title':'Useful'},{'url':'file:///bad','title':'Bad'}]}
        c=Conn(body=json.dumps(body).encode())
        rows=search('tile research','key',lambda h,timeout:c,web_only=True)
        self.assertEqual(rows,[('https://valid.test/a','Useful')])
        payload=json.loads(c.sent[1]['body']);self.assertNotIn('include_images',payload)
    def test_stock_search_restricts_domains(self):
        c=Conn(body=b'{"results":[]}')
        search('tile interior','key',lambda h,timeout:c,stock_only=True)
        payload=json.loads(c.sent[1]['body'])
        self.assertEqual(payload['include_domains'],['pexels.com','unsplash.com','pixabay.com'])
    def test_pexels_does_not_attribute_related_or_other_host_images_to_page(self):
        page='https://www.pexels.com/photo/modern-bathroom-12345/'
        result={'results':[{'url':page,'images':[
            'https://images.pexels.com/photos/99999/photo.jpg',
            'https://evil.test/photos/12345/photo.jpg',
            'https://images.pexels.com/photos/12345/photo.jpg',
            'https://images.pexels.com/photos/12345/photo.jpg?crop=1']},
            {'url':'https://fake-pexels.com/photo/modern-12345','images':['https://images.pexels.com/photos/12345/other.jpg']}]}
        rows=candidates(result,pexels_primary_only=True)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['source_url'],page)
        self.assertEqual(rows[0]['image_url'],'https://images.pexels.com/photos/12345/photo.jpg')
        self.assertEqual(rows[0]['rights_status'],'unverified')
    def test_unlinked_unsafe_and_duplicate_images_dropped(self):
        d={'images':['https://unlinked.test/x'],'results':[{'url':'https://host.test/a','images':['http://bad.test/x','https://x:secret@bad.test/x','https://ok.test/x','https://ok.test/x']},{'url':'file:///no','images':['https://ok.test/y']} ]}
        self.assertEqual([x['image_url'] for x in candidates(d)],['https://ok.test/x'])
    def test_response_failures_do_not_leak_secrets(self):
        for status,body in [(302,b'{"key":"sensitive"}'),(401,b'sensitive'),(200,b'{invalid'),(200,b'x'*1_000_001)]:
            c=Conn(status,body)
            with self.assertRaises(SearchError) as ex: search('tile photo','sensitive',lambda h,timeout:c)
            self.assertNotIn('sensitive',str(ex.exception));self.assertTrue(c.closed)
    def test_invalid_configuration_and_shapes(self):
        for query,key in [('tile',''),('x','key'),('tile','key\n')]:
            with self.assertRaises(SearchError):search(query,key)
        with self.assertRaises(SearchError):candidates({'results':None})
        self.assertEqual(candidates({'results':[{'url':'https://a.test','images':'bad'}]}),[])
