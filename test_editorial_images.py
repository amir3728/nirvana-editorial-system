import io
import json
import unittest
from unittest.mock import patch
from PIL import Image
import editorial as e
import editorial_images as im


class ContextualImageTests(unittest.TestCase):
    ARTICLE = ('<p>Introduction.</p><h2>Grout joints</h2>'
               '<p>A grout joint is the visible space between neighboring tiles. '
               'It separates their edges and contains joint material in the installation.</p>'
               '<h2>Other context</h2><p>This later section discusses selection criteria '
               'and practical questions to check before making any buying decisions.</p>')

    def metadata(self, **changes):
        info = {'mime':'image/jpeg','width':1200,'height':900,
                'thumburl':'https://thumb.wikimedia.org/wikipedia/commons/thumb/a/ab/tile.jpg/1280px-tile.jpg?utm_source=commons',
                'descriptionurl':'https://commons.wikimedia.org/wiki/File:Tile.jpg',
                'extmetadata':{'LicenseShortName':{'value':'CC0'},
                    'LicenseUrl':{'value':'http://creativecommons.org/publicdomain/zero/1.0/deed.en'},
                    'AttributionRequired':{'value':'false'},'Credit':{'value':'Own work'},
                    'Artist':{'value':'A Photographer'},'ImageDescription':{'value':'Tiles'}}}
        info.update(changes)
        return info

    def discovery(self, info):
        response={'query':{'pages':[{'index':1,'title':'File:Tile.jpg','imageinfo':[info]}]}}
        with patch.object(im,'fetch',return_value=(im.API+'?x=y',json.dumps(response),{})):
            return im.discover('grout joint tile')

    def test_sections_have_real_paragraph_insertion_point(self):
        out=im.sections(self.ARTICLE,e.plain)
        self.assertEqual(len(out),2)
        self.assertEqual(self.ARTICLE[out[0]['insert_at']-4:out[0]['insert_at']],'</p>')
        self.assertLessEqual(out[0]['insert_at'],self.ARTICLE.index('<h2>Other context'))

    def test_no_need_means_no_search(self):
        with patch.object(im,'discover',side_effect=AssertionError('must not search')):
            self.assertIsNone(im.choose(self.ARTICLE,e.plain,lambda _: {'needed':False},lambda *_:None))

    def test_untrusted_plan_invalid_ids_queries_rejected(self):
        for result in ({'needed':True,'section_id':True,'visual':'clear tile grout joint','query':'tile grout joint'},
                       {'needed':True,'section_id':0,'visual':'clear tile grout joint','query':'https://bad.example/'},
                       {'needed':'true','section_id':0,'visual':'clear tile grout joint','query':'tile grout joint'}):
            self.assertIsNone(im.plan(self.ARTICLE,e.plain,lambda _,r=result:r))

    def test_cc0_own_work_and_fixed_cdn_only(self):
        good=self.discovery(self.metadata())
        self.assertEqual(len(good),1)
        self.assertNotIn('?',good[0]['thumb'])
        for u in ('https://creativecommons.org/publicdomain/zero/1.0evil',
                  'https://creativecommons.org.evil.test/publicdomain/zero/1.0/',
                  'https://creativecommons.org/licenses/by/4.0/'):
            item=self.metadata();item['extmetadata']['LicenseUrl']={'value':u}
            self.assertEqual(self.discovery(item),[])
        for thumb in ('https://upload.wikimedia.org.evil.test/wikipedia/commons/x.jpg',
                      'https://127.0.0.1/wikipedia/commons/x.jpg',
                      'https://upload.wikimedia.org/elsewhere/x.jpg'):
            self.assertEqual(self.discovery(self.metadata(thumburl=thumb)),[])
        item=self.metadata();item['extmetadata']['Credit']={'value':'Third party'}
        self.assertEqual(self.discovery(item),[])
        item=self.metadata();item['extmetadata']['Restrictions']={'value':'Some restrictions'}
        self.assertEqual(self.discovery(item),[])

    def test_webp_processing_and_bad_image_rejection(self):
        source=io.BytesIO(); Image.new('RGB',(1600,1000),'#a98c6a').save(source,'JPEG')
        data,w,h=im.prepare(source.getvalue())
        self.assertLessEqual(len(data),150000);self.assertEqual((w,h),(1280,800))
        self.assertEqual(Image.open(io.BytesIO(data)).format,'WEBP')
        with self.assertRaises(Exception): im.prepare(b'not an image')
        small=io.BytesIO();Image.new('RGB',(20,20)).save(small,'PNG')
        with self.assertRaises(Exception): im.prepare(small.getvalue())

    def test_candidate_must_pass_vision_before_selection(self):
        plan={'id':0,'heading':'Joint','text':'x'*100,'insert_at':100,'visual':'visible tile joint','query':'tile grout joint'}
        candidate={'title':'File:Tile.jpg','description':'tiles','thumb':'x','artist':'Jane','page':'https://commons.wikimedia.org/wiki/File:Tile.jpg','license_name':'CC0','license_url':im.CC0}
        with patch.object(im,'plan',return_value=plan),patch.object(im,'discover',return_value=[candidate]), \
             patch.object(im,'download_thumbnail',return_value=b'raw'),patch.object(im,'prepare',return_value=(b'webp',1200,800)):
            self.assertIsNone(im.choose(self.ARTICLE,e.plain,None,lambda *_:{'accept':False}))
            self.assertIsNone(im.choose(self.ARTICLE,e.plain,None,lambda *_:{'accept':True,'alt':'x'}))
            out=im.choose(self.ARTICLE,e.plain,None,lambda *_:{'accept':True,'alt':'A close view of a tile joint'})
            self.assertEqual(out['alt'],'A close view of a tile joint')

    def test_groq_requires_every_visual_check(self):
        candidate={'title':'File:Tile.jpg','description':'A tile'}
        target={'heading':'Joint','text':'Joint text','visual':'Tile joint'}
        fake=io.BytesIO();Image.new('RGB',(640,640)).save(fake,'WEBP')
        good={k:True for k in ('matches_detail','explains_section','professional_quality',
              'no_watermark_or_logo_or_text','no_identifiable_people','not_misleading')}
        good['alt']='A tile and grout joint'
        def run(verdict):
            result={'choices':[{'finish_reason':'stop','message':{'content':json.dumps(verdict)}}]}
            return im.assess_with_groq(target,candidate,fake.getvalue(),api=lambda *a,**kw:(result,{}),
                         required=lambda _:'dummy',system_rules='system',plain=e.plain,consume_request=lambda:None)
        self.assertTrue(run(good)['accept'])
        for key in list(good)[:-1]:
            self.assertFalse(run({**good,key:False})['accept'])

    def test_figure_has_local_source_alt_and_attribution(self):
        candidate={'candidate':{'artist':'Alice <script>evil</script>','page':'https://commons.wikimedia.org/wiki/File:Tile.jpg','license_name':'CC0','license_url':im.CC0},
                   'alt':'A tile and grout joint','width':1000,'height':800}
        out=im.figure(candidate,'https://nirvanaport.com/wp-content/uploads/2026/11/tile.webp')
        self.assertIn('alt="A tile and grout joint"',out);self.assertIn('Wikimedia Commons',out)
        self.assertIn('creativecommons.org/publicdomain/zero/1.0/',out)
        self.assertNotIn('<script>',out)
        with self.assertRaises(ValueError): im.figure(candidate,'https://other.example/tile.webp')

if __name__=='__main__': unittest.main()
