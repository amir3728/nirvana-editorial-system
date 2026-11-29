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

    def setUp(self):
        self.directory_patch=patch.object(im,'discover_photo_directory',return_value=[])
        self.directory_mock=self.directory_patch.start()
        self.addCleanup(self.directory_patch.stop)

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

    def test_generated_diagram_is_grounded_and_does_not_use_external_search(self):
        article=('<h2>Measuring floor area</h2><p>For an L-shaped room floor, divide the space '
                 'into smaller rectangles, calculate each and sum their areas before ordering tiles.</p>')
        model=lambda _: {'needed':True,'section_id':0,'visual':'Diagram of an L-shaped floor divided into rectangles','query':'floor plan tile'}
        with patch.object(im,'discover',side_effect=AssertionError('No external image is needed')):
            result=im.choose(article,e.plain,model,lambda *_:None)
        self.assertEqual(result['status'],'selected')
        image=result['image']
        self.assertEqual(image['candidate']['kind'],'original-l-shape')
        self.assertEqual(image['target']['insert_at'],len(article))
        self.assertLessEqual(len(image['webp']),150000)
        with Image.open(io.BytesIO(image['webp'])) as picture:
            self.assertEqual(picture.size,(1280,820))
        figure=im.figure(image,'https://nirvanaport.com/wp-content/uploads/example.webp')
        self.assertIn('Illustrative diagram',figure)
        self.assertNotIn('Wikimedia',figure)

    def test_generated_diagram_accepts_real_rectangular_plan_wording(self):
        target={'text':'For L-shaped rooms break the space into smaller rectangles, calculate each individually, and sum the totals.',
                'visual':'Diagram of an L-shaped room floor plan divided into rectangular sections with dimensions labeled, showing a doorway cutout subtracted from the total area',
                'insert_at':100}
        self.assertIsNotNone(im.generated_l_shape(target))

    def test_generated_diagram_never_fills_unrelated_or_ungrounded_visual(self):
        target={'text':'An L-shaped room floor is attractive with matching colors.',
                'visual':'Diagram of an L-shaped floor divided into rectangles'}
        self.assertIsNone(im.generated_l_shape(target))
        target['text']='For an L-shaped room divide the floor into rectangles and sum the areas.'
        target['visual']='A closeup of a ceramic tile cutter'
        self.assertIsNone(im.generated_l_shape(target))
        target['visual']='Photograph of L-shaped floor plan divided into rectangles'
        self.assertIsNone(im.generated_l_shape(target))

    def test_search_is_attempted_even_when_image_is_optional(self):
        with self.assertRaisesRegex(ValueError,'search is required'):
            im.choose(self.ARTICLE,e.plain,lambda _: {'needed':False},lambda *_:None)

    def test_required_image_planning_cannot_decline(self):
        calls=[]
        def no_image(prompt):
            calls.append(prompt)
            return {'needed':False}
        with self.assertRaisesRegex(ValueError,'required'):
            im.plan(self.ARTICLE,e.plain,no_image,topic='Tile grout',required=True)
        self.assertEqual(len(calls),2)
        self.assertIn('An image search is required',calls[0])
        self.assertIn('broadly relevant',calls[0])

    def test_topic_is_passed_to_vision_target(self):
        result={'needed':True,'section_id':0,'visual':'A tiled surface and grout lines','query':'tile grout'}
        target=im.plan(self.ARTICLE,e.plain,lambda _:result,topic='Tile grout')
        self.assertEqual(target['topic'],'Tile grout')

    def test_planner_requests_neutral_specific_concept_not_named_product(self):
        prompts=[]
        im.plan(self.ARTICLE,e.plain,lambda prompt:prompts.append(prompt) or {'needed':True,'section_id':0,'visual':'visible ceramic tile grout','query':'tile grout'})
        self.assertIn('neutral, unbranded example',prompts[0])
        self.assertIn('never imply a generic image depicts a named product',prompts[0])
        self.assertIn('either a clear diagram or a photograph',prompts[0])
        self.assertIn('specific colors or other incidental details',prompts[0])

    def test_untrusted_plan_invalid_ids_queries_rejected(self):
        for result in ({'needed':True,'section_id':True,'visual':'clear tile grout joint','query':'tile grout joint'},
                       {'needed':True,'section_id':0,'visual':'clear tile grout joint','query':'https://bad.example/'},
                       {'needed':True,'section_id':0,'visual':'clear tile grout joint','query':'one'}):
            with self.assertRaises(ValueError): im.plan(self.ARTICLE,e.plain,lambda _,r=result:r)

    def test_invalid_plan_gets_only_one_format_retry(self):
        responses=[{'needed':True,'section_id':0,'visual':'x'*181,'query':'tile grout'},
                   {'needed':True,'section_id':0,'visual':'visible tile grout joints','query':'tile grout'}]
        prompts=[]
        out=im.plan(self.ARTICLE,e.plain,lambda prompt:prompts.append(prompt) or responses.pop(0))
        self.assertEqual(out['id'],0);self.assertEqual(len(prompts),2)
        self.assertIn('last plan failed',prompts[1])
        calls=[]
        with self.assertRaises(ValueError):
            im.plan(self.ARTICLE,e.plain,lambda prompt:calls.append(prompt) or {'needed':True,'section_id':0,'visual':'x'*181,'query':'tile grout'})
        self.assertEqual(len(calls),2)

    def test_query_safely_compacts_model_search(self):
        result={'needed':True,'section_id':0,'visual':'side by side color grout joint comparison',
                'query':'tile grout colour comparison'}
        self.assertEqual(im.plan(self.ARTICLE,e.plain,lambda _:result)['query'],'grout color')
        result['query']='large format installation'
        self.assertEqual(im.plan(self.ARTICLE,e.plain,lambda _:result)['query'],'large format tile')
        result['general_query']='ceramic tile installation'
        self.assertEqual(im.plan(self.ARTICLE,e.plain,lambda _:result)['general_query'],'ceramic tile installation')
        result['general_query']='https://example.com/'
        self.assertEqual(im.plan(self.ARTICLE,e.plain,lambda _:result)['general_query'],'large format tile')

    def test_planner_receives_overall_article_for_broad_fallback(self):
        prompts=[]
        result={'needed':True,'section_id':0,'visual':'visible tile grout joints',
                'query':'tile grout','general_query':'tiling installation'}
        im.plan(self.ARTICLE,e.plain,lambda prompt:prompts.append(prompt) or result,topic='Tile guide')
        self.assertIn('article_overview',prompts[0])
        self.assertIn('whole article',prompts[0])

    def test_comparison_can_use_diagram_without_changing_details(self):
        result={'needed':True,'section_id':0,
                'visual':'Photograph of matching and contrasting grout joints on tiles side by side',
                'query':'tile grout'}
        planned=im.plan(self.ARTICLE,e.plain,lambda _:result)
        self.assertEqual(planned['visual'],'A clear depiction of matching and contrasting grout joints on tiles side by side')
        result['visual']='Photograph of a worker applying grout to tiles'
        self.assertEqual(im.plan(self.ARTICLE,e.plain,lambda _:result)['visual'],result['visual'])

    def test_one_broader_search_never_bypasses_visual_check(self):
        target={'id':0,'heading':'Joint','text':'x'*100,'insert_at':100,'visual':'visible tile joint','query':'tile grout color'}
        calls=[]
        def discover(query):
            calls.append(query)
            return []
        with patch.object(im,'plan',return_value=target),patch.object(im,'discover',side_effect=discover), patch.object(im,'discover_openverse',return_value=[]):
            self.assertEqual(im.choose(self.ARTICLE,e.plain,None,None)['status'],'needed_unavailable')
        self.assertEqual(calls,['tile grout color','grout color'])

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

    def test_attributable_unported_licenses_and_exact_matching_only(self):
        for kind in ('BY','BY-SA'):
            for version in ('2.0','2.5','3.0','4.0'):
                item=self.metadata()
                item['extmetadata'].update({'LicenseShortName':{'value':'CC '+kind+' '+version},
                    'LicenseUrl':{'value':'https://creativecommons.org/licenses/'+kind.lower()+'/'+version+'/'},
                    'AttributionRequired':{'value':'true'}})
                self.assertEqual(len(self.discovery(item)),1)
                item['extmetadata']['LicenseUrl']={'value':'https://creativecommons.org/licenses/'+kind.lower()+'/'+version+'/de/'}
                self.assertEqual(self.discovery(item),[])
        item=self.metadata();item['extmetadata']['Copyright']={'value':'specific notice'}
        self.assertEqual(self.discovery(item),[])

    def test_twenty_candidates_can_be_ranked_not_just_first_four(self):
        pages=[]
        for idx in range(10):
            pages.append({'index':idx,'title':'File:Tile '+str(idx)+'.jpg','imageinfo':[self.metadata()]})
        with patch.object(im,'fetch',return_value=(im.API+'?x=y',json.dumps({'query':{'pages':pages}}),{})):
            self.assertEqual(len(im.discover('tile grout')),10)

    def test_openverse_is_only_an_index_and_metadata_is_verified(self):
        records={'results':[{'source':'wikimedia','foreign_landing_url':'https://commons.wikimedia.org/w/index.php?curid=123'},
                            {'source':'wikimedia','foreign_landing_url':'https://commons.wikimedia.org.evil.test/w/index.php?curid=124'},
                            {'source':'flickr','foreign_landing_url':'https://commons.wikimedia.org/w/index.php?curid=125'}]}
        page={'pageid':123,'title':'File:Tile.jpg','imageinfo':[self.metadata()]}
        commons={'query':{'pages':[page,{'pageid':124,'missing':True}]}}
        with patch.object(im,'fetch',side_effect=[('https://api.openverse.org/v1/images/?x=y',json.dumps(records),{}),
                                                  (im.API+'?x=y',json.dumps(commons),{})]) as fetch:
            rows=im.discover_openverse('tile grout')
        self.assertEqual(len(rows),1)
        self.assertIn('pageids=123',fetch.call_args_list[1].args[0])
        self.assertNotIn('124',fetch.call_args_list[1].args[0])
        page['imageinfo'][0]['extmetadata']['LicenseShortName']={'value':'All rights reserved'}
        with patch.object(im,'fetch',side_effect=[('https://api.openverse.org/v1/images/?x=y',json.dumps(records),{}),
                                                  (im.API+'?x=y',json.dumps(commons),{})]):
            self.assertEqual(im.discover_openverse('tile grout'),[])

    def test_webp_processing_and_bad_image_rejection(self):
        source=io.BytesIO(); Image.new('RGB',(1600,1000),'#a98c6a').save(source,'JPEG')
        data,w,h=im.prepare(source.getvalue())
        self.assertLessEqual(len(data),150000);self.assertEqual((w,h),(1280,800))
        self.assertEqual(Image.open(io.BytesIO(data)).format,'WEBP')
        with self.assertRaises(Exception): im.prepare(b'not an image')
        small=io.BytesIO();Image.new('RGB',(20,20)).save(small,'PNG')
        with self.assertRaises(Exception): im.prepare(small.getvalue())

    def test_high_detail_landscape_is_resized_to_fit_webp_limit(self):
        source=io.BytesIO()
        Image.effect_noise((1280,694),60).convert('RGB').save(source,'JPEG',quality=95)
        self.assertGreater(len(source.getvalue()),150000)
        data,w,h=im.prepare(source.getvalue())
        self.assertLessEqual(len(data),150000)
        self.assertGreaterEqual(w,800)
        self.assertGreaterEqual(h,450)
        self.assertEqual(Image.open(io.BytesIO(data)).format,'WEBP')

    def test_metadata_ranking_prioritizes_detail_and_deduplicates_without_accepting(self):
        target={'query':'grout color','visual':'contrasting grout joints in a tile grid','heading':'Grout color'}
        generic={'title':'File:Blue sky.jpg','description':'sky','thumb':'x','page':'https://commons.wikimedia.org/wiki/File:Sky.jpg'}
        relevant={'title':'File:Grout color.jpg','description':'Contrasting grout between tiles','thumb':'x','page':'https://commons.wikimedia.org/wiki/File:Grout.jpg'}
        self.assertEqual(im.rank_candidates([generic,relevant,relevant],target),[relevant,generic])
        with patch.object(im,'plan',return_value=target),patch.object(im,'discover',return_value=[generic,relevant]), \
             patch.object(im,'discover_openverse',return_value=[]),patch.object(im,'download_thumbnail',return_value=b'raw'), \
             patch.object(im,'prepare',return_value=(b'webp',1200,800)):
            seen=[]
            result=im.choose(self.ARTICLE,e.plain,None,lambda t,c,d:seen.append(c['page']) or {'accept':False})
        self.assertEqual(seen[0],relevant['page']);self.assertEqual(result['status'],'needed_unavailable')

    def test_broad_search_runs_even_if_exact_search_returns_irrelevant_candidate(self):
        target={'id':0,'heading':'Grout color','text':'x'*100,'insert_at':100,
                'visual':'contrasting grout joints between tiles','query':'tile grout color'}
        generic={'title':'File:Sky.jpg','description':'sky','thumb':'x','page':'sky'}
        relevant={'title':'File:Grout color.jpg','description':'contrasting grout joints','thumb':'y','page':'grout'}
        calls=[]; assessed=[]
        def discover(query):
            calls.append(query)
            return [generic] if query=='tile grout color' else [generic,relevant]
        def assess(t,c,d):
            assessed.append(c['page']); return {'accept':True,'alt':'Contrasting grout joints in tile'}
        with patch.object(im,'plan',return_value=target),patch.object(im,'discover',side_effect=discover), \
             patch.object(im,'discover_openverse',return_value=[]),patch.object(im,'download_thumbnail',return_value=b'raw'), \
             patch.object(im,'prepare',return_value=(b'webp',1200,800)):
            result=im.choose(self.ARTICLE,e.plain,None,assess)
        self.assertEqual(calls,['tile grout color','grout color'])
        self.assertEqual(assessed,['grout'])
        self.assertEqual(result['image']['candidate'],relevant)

    def test_broad_search_failure_keeps_exact_candidates(self):
        target={'id':0,'heading':'Grout','text':'x'*100,'insert_at':100,'visual':'tile grout joint','query':'tile grout color'}
        c={'title':'File:Grout.jpg','description':'grout','thumb':'x','page':'grout'}
        def discover(query):
            if query=='grout color': raise ValueError('unavailable')
            return [c]
        with patch.object(im,'plan',return_value=target),patch.object(im,'discover',side_effect=discover), \
             patch.object(im,'discover_openverse',return_value=[]),patch.object(im,'download_thumbnail',return_value=b'raw'), \
             patch.object(im,'prepare',return_value=(b'webp',1200,800)):
            result=im.choose(self.ARTICLE,e.plain,None,lambda *_:{'accept':True,'alt':'A tile grout joint comparison'})
        self.assertEqual(result['status'],'selected')

    def test_candidate_must_pass_vision_before_selection(self):
        plan={'id':0,'heading':'Joint','text':'x'*100,'insert_at':100,'visual':'visible tile joint','query':'tile grout joint'}
        candidate={'title':'File:Tile.jpg','description':'tiles','thumb':'x','artist':'Jane','page':'https://commons.wikimedia.org/wiki/File:Tile.jpg','license_name':'CC0','license_url':im.CC0}
        with patch.object(im,'plan',return_value=plan),patch.object(im,'discover',return_value=[candidate]), \
             patch.object(im,'discover_openverse',return_value=[]),patch.object(im,'download_thumbnail',return_value=b'raw'),patch.object(im,'prepare',return_value=(b'webp',1200,800)):
            self.assertEqual(im.choose(self.ARTICLE,e.plain,None,lambda *_:{'accept':False})['status'],'needed_unavailable')
            self.assertEqual(im.choose(self.ARTICLE,e.plain,None,lambda *_:{'accept':True,'alt':'x'})['status'],'needed_unavailable')
            out=im.choose(self.ARTICLE,e.plain,None,lambda *_:{'accept':True,'alt':'A close view of a tile joint'})
            self.assertEqual(out['image']['alt'],'A close view of a tile joint')

    def test_groq_requires_every_visual_check(self):
        candidate={'title':'File:Tile.jpg','description':'A tile'}
        target={'heading':'Joint','text':'Joint text','visual':'Tile joint'}
        fake=io.BytesIO();Image.new('RGB',(640,640)).save(fake,'WEBP')
        good={k:True for k in ('broadly_relevant','professional_quality',
              'no_watermark_or_logo_or_text','no_identifiable_people','not_misleading')}
        good['alt']='A tile and grout joint'
        def run(verdict):
            result={'choices':[{'finish_reason':'stop','message':{'content':json.dumps(verdict)}}]}
            return im.assess_with_groq(target,candidate,fake.getvalue(),api=lambda *a,**kw:(result,{}),
                         required=lambda _:'dummy',system_rules='system',plain=e.plain,consume_request=lambda:None)
        self.assertTrue(run(good)['accept'])
        for key in list(good)[:-1]:
            self.assertFalse(run({**good,key:False})['accept'])

    def test_vision_rate_limit_gets_one_bounded_retry(self):
        candidate={'title':'Tile','description':'Tile'}
        target={'heading':'Tile','text':'Tile text','visual':'Tile floor'}
        fake=io.BytesIO();Image.new('RGB',(640,640)).save(fake,'WEBP')
        good={k:True for k in ('broadly_relevant','professional_quality','no_watermark_or_logo_or_text',
                                'no_identifiable_people','not_misleading')}
        good['alt']='A ceramic tile floor'
        response={'choices':[{'finish_reason':'stop','message':{'content':json.dumps(good)}}]}
        calls=[]
        def api(*_):
            calls.append(1)
            if len(calls)==1: raise e.Stop('Groq returned HTTP 429')
            return response,{}
        consumed=[]
        with patch.object(im.time,'sleep') as sleep:
            result=im.assess_with_groq(target,candidate,fake.getvalue(),api=api,required=lambda _:'fake',
                                       system_rules='system',plain=e.plain,consume_request=lambda:consumed.append(1))
        self.assertTrue(result['accept'])
        self.assertEqual(len(consumed),2)
        sleep.assert_called_once_with(30)

    def test_report_records_queries_rejections_and_vision_errors(self):
        target={'id':0,'heading':'Tile','text':'x'*100,'insert_at':100,'visual':'tile floor','query':'ceramic floor tile'}
        candidate={'title':'File:Tile.jpg','description':'tile','thumb':'x',
                   'page':'https://commons.wikimedia.org/wiki/File:Tile.jpg'}
        with patch.object(im,'plan',return_value=target),patch.object(im,'discover_openverse',side_effect=ValueError('secret must not be logged')), \
             patch.object(im,'discover',return_value=[candidate]),patch.object(im,'download_thumbnail',return_value=b'raw'), \
             patch.object(im,'prepare',return_value=(b'webp',1200,800)):
            result=im.choose(self.ARTICLE,e.plain,None,lambda *_:{'accept':False,'reasons':['broadly_relevant']})
        report=result['report']
        self.assertEqual([x['query'] for x in report['searches'] if 'WordPress' not in x['provider']],
                         ['ceramic floor tile','ceramic floor tile','floor tile'])
        self.assertEqual(next(x for x in report['searches'] if x['provider'].startswith('Openverse'))['error'],'ValueError')
        self.assertEqual(report['checked'][0]['reasons'],['broadly_relevant'])
        self.assertNotIn('secret',json.dumps(report))

    def test_general_floor_fallback_is_still_visually_screened(self):
        target={'id':0,'heading':'PEI','text':'x'*100,'insert_at':100,'visual':'tile illustration','query':'pei rating tile'}
        candidate={'title':'File:Floor.jpg','description':'tile floor','thumb':'x',
                   'page':'https://commons.wikimedia.org/wiki/File:Floor.jpg'}
        def discover(query):
            return [candidate] if query=='ceramic tile floor' else []
        with patch.object(im,'plan',return_value=target),patch.object(im,'discover_openverse',return_value=[]), \
             patch.object(im,'discover',side_effect=discover),patch.object(im,'download_thumbnail',return_value=b'raw'), \
             patch.object(im,'prepare',return_value=(b'webp',1200,800)):
            rejected=im.choose(self.ARTICLE,e.plain,None,lambda *_:{'accept':False,'reasons':['broadly_relevant']},required=True)
            accepted=im.choose(self.ARTICLE,e.plain,None,lambda *_:{'accept':True,'alt':'A ceramic tile floor'},required=True)
        self.assertEqual(rejected['status'],'needed_unavailable')
        self.assertEqual(accepted['status'],'selected')
        self.assertEqual(rejected['report']['searches'][-1]['query'],'tile floor')

    def test_overall_article_search_runs_before_generic_floor(self):
        target={'id':0,'heading':'Grout','text':'x'*100,'insert_at':100,'visual':'tile installation',
                'query':'grout joint tile','general_query':'tiling installation'}
        calls=[]
        def discover(query):
            calls.append(query)
            return []
        with patch.object(im,'plan',return_value=target),patch.object(im,'discover_openverse',return_value=[]), \
             patch.object(im,'discover',side_effect=discover):
            result=im.choose(self.ARTICLE,e.plain,None,lambda *_:None,required=True)
        self.assertEqual(result['status'],'needed_unavailable')
        self.assertEqual(calls[-3:],['tiling installation','ceramic tile floor','tile floor'])

    def test_topical_fallbacks_precede_generic_and_generic_only_for_third(self):
        target={'id':0,'heading':'Slip','text':'x'*100,'insert_at':100,'visual':'slip rating',
                'query':'slip rated tile','general_query':'tile floor safety','related_query':'bathroom tile'}
        calls=[]
        with patch.object(im,'plan',return_value=target),patch.object(im,'discover_openverse',return_value=[]), \
             patch.object(im,'discover',side_effect=lambda q:calls.append(q) or []):
            im.choose(self.ARTICLE,e.plain,None,None,required=False)
            self.assertEqual(calls,['slip rated tile','rated tile','tile floor safety','bathroom tile'])
            calls.clear()
            im.choose(self.ARTICLE,e.plain,None,None,required=True)
            self.assertEqual(calls,['slip rated tile','rated tile','tile floor safety','bathroom tile','ceramic tile floor','tile floor'])

    def test_generic_candidate_can_be_reassessed_only_at_last_resort(self):
        target={'id':0,'heading':'Slip','text':'x'*100,'insert_at':100,'visual':'slip rating',
                'query':'slip rated tile','general_query':'ceramic tile floor','related_query':'bathroom tile'}
        candidate={'title':'File:Floor.jpg','description':'tile floor','thumb':'x','page':'example'}
        levels=[]
        def assess(t,*_):
            levels.append(t.get('fallback_level','topic'))
            return {'accept':'fallback_level' in t,'alt':'A ceramic tile floor'}
        with patch.object(im,'plan',return_value=target),patch.object(im,'discover_openverse',return_value=[]), \
             patch.object(im,'discover',side_effect=lambda q:[candidate] if q=='ceramic tile floor' else []), \
             patch.object(im,'download_thumbnail',return_value=b'raw'),patch.object(im,'prepare',return_value=(b'webp',1200,800)):
            self.assertEqual(im.choose(self.ARTICLE,e.plain,None,assess,required=False)['status'],'needed_unavailable')
            levels.clear()
            self.assertEqual(im.choose(self.ARTICLE,e.plain,None,assess,required=True)['status'],'selected')
        self.assertEqual(len(levels),2)
        self.assertEqual(levels[0],'topic')
        self.assertIn('last-resort editorial',levels[1])

    def test_cc_by_caption_keeps_required_license_and_modification(self):
        c={'candidate':{'title':'File:Tile.jpg','artist':'Jane','page':'https://commons.wikimedia.org/wiki/File:Tile.jpg',
                        'license_name':'CC BY 4.0','license_url':'https://creativecommons.org/licenses/by/4.0/'},
           'alt':'A tile floor','width':1000,'height':800}
        caption=im.figure(c,'https://nirvanaport.com/wp-content/uploads/example.webp')
        self.assertIn('Jane',caption);self.assertIn('Tile.jpg',caption)
        self.assertIn('CC BY 4.0',caption);self.assertIn('resized, WebP',caption)

    def test_pexels_api_validates_identity_and_rejects_other_hosts(self):
        good={'id':123,'width':2400,'height':1600,'url':'https://www.pexels.com/photo/ceramic-tile-123/',
              'photographer':'Example Photographer','alt':'Ceramic tile floor',
              'src':{'large2x':'https://images.pexels.com/photos/123/pexels-photo-123.jpeg?w=1880'}}
        wrong={**good,'id':124}
        class Response:
            status=200
            def read(self,*_): return json.dumps({'photos':[good,wrong]}).encode()
        class Connection:
            def request(self,*args,**kw):
                self.path=args[1];self.headers=kw['headers']
            def getresponse(self): return Response()
            def close(self): pass
        conn=Connection()
        with patch.object(im,'_target',return_value=('api.pexels.com','/v1/search?query=tile',('dummy',))), \
             patch.object(im,'_PinnedHTTPSConnection',return_value=conn):
            rows=im.discover_pexels('ceramic tile','fake-token')
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['kind'],'pexels')
        self.assertEqual(conn.headers['Authorization'],'fake-token')
        self.assertNotIn('fake-token',conn.path)
        self.assertEqual(rows[0]['thumb'],'https://images.pexels.com/photos/123/pexels-photo-123.jpeg?auto=compress&cs=tinysrgb&w=1280')
        with self.assertRaises(ValueError): im.download_pexels('https://images.pexels.com.evil.test/photos/123/a.jpg?auto=compress&cs=tinysrgb&w=1280')

    def test_tavily_uses_name_or_id_and_requires_matching_photo(self):
        photo={'url':'https://www.pexels.com/photo/tile-floor-123/',
               'title':'Tile floor', 'raw_content':'Photo by Jane Smith\n\nLicense\n\nFree',
               'images':[{'url':'https://images.pexels.com/photos/123/pexels-photo-123.jpeg?w=1280',
                          'description':'A tile floor'}]}
        with patch.object(im,'tavily_photo_search_data',return_value={'results':[photo]}):
            rows=im.discover_tavily_pexels('tile floor','key')
        self.assertEqual(rows[0]['artist'],'Jane Smith')
        self.assertEqual(rows[0]['photo_id'],'123')
        for raw in ('A photographer biography\n\nLicense\n\nFree','License\n\nFree\n\nPhoto by Someone Else',''):
            with patch.object(im,'tavily_photo_search_data',return_value={'results':[{**photo,'raw_content':raw}]}):
                found=im.discover_tavily_pexels('tile floor','key')
            self.assertEqual(found[0]['artist'],'')
            self.assertEqual(found[0]['photo_id'],'123')
            fig=im.figure({'candidate':found[0],'alt':'A tiled floor surface','width':1024,'height':683},'https://nirvanaport.com/wp-content/uploads/example.webp')
            self.assertIn('Pexels #123',fig);self.assertIn('https://www.pexels.com/photo/tile-floor-123/',fig)
            self.assertNotIn('Someone Else',fig)
        for invalid in ({**photo,'images':[{'url':'https://images.pexels.com/photos/999/pexels-photo-999.jpeg'}]},
                        {**photo,'url':'https://www.pexels.com.evil.test/photo/tile-floor-123/'},
                        {**photo,'images':[{'url':'https://images.pexels.com.evil.test/photos/123/x.jpeg'}]}):
            with patch.object(im,'tavily_photo_search_data',return_value={'results':[invalid]}):
                self.assertEqual(im.discover_tavily_pexels('tile floor','key'),[])

    def test_tavily_gallery_extracts_photo_id_without_fabricating_artist(self):
        gallery={'url':'https://www.pexels.com/search/tile%20floor/', 'title':'Tile floor photos',
                 'raw_content':'![Blue ceramic tiles](https://images.pexels.com/photos/32021732/pexels-photo-32021732/free-photo-of-colorful-vintage-ceramic-tiles-pattern.jpeg?w=500)', 'images':[]}
        with patch.object(im,'tavily_photo_search_data',return_value={'results':[gallery]}):
            found=im.discover_tavily_pexels('tile floor','key')
        self.assertEqual(len(found),1)
        self.assertEqual(found[0]['artist'],'')
        self.assertEqual(found[0]['photo_id'],'32021732')
        self.assertEqual(found[0]['page'],'https://www.pexels.com/photo/32021732/')
        self.assertEqual(found[0]['description'],'Blue ceramic tiles')
        self.assertIn('/pexels-photo-32021732/free-photo-of-',found[0]['thumb'])
        self.assertIsNone(im._pexels_image('https://images.pexels.com/photos/32021732/pexels-photo-9999/x.jpg'))
        self.assertIsNone(im._pexels_image('https://images.pexels.com/photos/32021732/pexels-photo-9999.jpeg'))

    def test_local_editorial_fallback_does_not_require_search_or_vision(self):
        with patch.dict(e.os.environ,{'GROQ_API_KEY':''}):
            mandatory=e.choose_context_image(self.ARTICLE,topic='Slip resistance tile floor',required_image=True)
            optional=e.choose_context_image(self.ARTICLE,topic='Slip resistance tile floor',required_image=False)
        self.assertEqual(mandatory['status'],'selected')
        self.assertEqual(mandatory['report']['outcome'],'bundled_editorial')
        image=mandatory['image']
        self.assertLessEqual(len(image['webp']),150000)
        self.assertEqual(self.ARTICLE[image['target']['insert_at']-4:image['target']['insert_at']],'</p>')
        self.assertIn(image['candidate']['page'],im.figure(image,'https://nirvanaport.com/wp-content/uploads/example.webp'))
        with Image.open(io.BytesIO(image['webp'])) as pic:
            self.assertEqual(pic.format,'WEBP');self.assertEqual(pic.size,(image['width'],image['height']))
        self.assertEqual(optional['status'],'unknown')

    def test_every_bundled_photo_is_intact_and_creditable(self):
        import hashlib
        from pathlib import Path
        for item in im._BUNDLED:
            with self.subTest(image=item['file']):
                blob=(Path(im.__file__).parent/'assets'/'editorial-fallback'/item['file']).read_bytes()
                self.assertEqual(hashlib.sha256(blob).hexdigest(),item['sha256'])
                self.assertLessEqual(len(blob),150000)
                with Image.open(io.BytesIO(blob)) as pic:
                    self.assertEqual(pic.format,'WEBP');self.assertEqual(pic.size,(item['width'],item['height']))
                out=im.figure({'candidate':item['candidate'],'alt':item['alt'],'width':item['width'],'height':item['height']},'https://nirvanaport.com/wp-content/uploads/example.webp')
                self.assertIn(item['candidate']['page'],out)
                self.assertIn(item['candidate']['artist'],out)

    def test_offline_last_resort_completes_draft_and_review_without_publishing(self):
        import copy
        polished={'title':'Slip safety guide','seo_title':'Slip safety guide','primary_keyword':'slip safety', 'meta_description':'A tile buyer guide','slug':'slip-safety-guide'}
        content=self.ARTICLE+'\n<!-- '+e.SOURCE_NOTE+' -->\n<!-- '+e.MARKER+' -->'
        with patch.dict(e.os.environ,{'GROQ_API_KEY':''}):
            chosen=e.choose_context_image(self.ARTICLE,topic=polished['title'],required_image=True)
        self.assertEqual(chosen['status'],'selected')
        state={'post':None,'alt':''}
        media={'id':99,'post':5,'mime_type':'image/webp',
               'source_url':'https://nirvanaport.com/wp-content/uploads/example.webp'}
        writes=[]
        def wp(path,data=None,method=None):
            writes.append((path,data,method))
            if path=='/posts' and method=='POST':
                state['post']={'id':5,'author':4,'status':'draft','title':{'raw':data['title']},
                    'content':{'raw':data['content']},'excerpt':{'raw':data['excerpt']},'slug':data['slug'],
                    'featured_media':0,'categories':[],'tags':[]}
                return {'id':5}
            if path=='/media/99' and method=='POST': state['alt']=data['alt_text'];return {}
            if path=='/media/99?context=edit': return {**media,'alt_text':state['alt']}
            if path=='/posts/5' and method=='POST':
                for key,value in data.items():
                    if key in ('title','content'): state['post'][key]={'raw':value}
                    else: state['post'][key]=value
                return copy.deepcopy(state['post'])
            raise AssertionError('Unexpected API operation '+path)
        with patch.object(e,'wp',side_effect=wp),patch.object(e,'current_post',side_effect=lambda _pid:copy.deepcopy(state['post'])), \
             patch.object(e,'upload_context_image',return_value=media),patch.object(e,'set_and_verify_rankmath'), \
             patch.object(e,'read_rankmath',return_value=e.seo_values(polished)),patch.object(e,'send') as send:
            e.create_review_draft(polished,content,4,chosen['image'])
        self.assertTrue(e.post_has_image(state['post']))
        self.assertEqual(state['post']['status'],'draft')
        self.assertEqual(e.title(state['post']),polished['title'])
        self.assertIn('figcaption',e.raw(state['post']))
        self.assertEqual(send.call_count,1)
        self.assertFalse(any(data and data.get('status')=='publish' for _,data,_ in writes))

    def test_bundled_fallback_skips_corrupt_files_and_needs_a_paragraph(self):
        fake={**im._BUNDLED[0],'sha256':'0'*64}
        with patch.object(im,'_BUNDLED',[fake,im._BUNDLED[1]]):
            image=im.bundled_editorial_image(self.ARTICLE,e.plain,'grout floor')
        self.assertEqual(image['candidate']['artist'],'Samiknoov')
        with self.assertRaises(ValueError): im.bundled_editorial_image('<h2>No paragraph</h2>',e.plain,'tile')
        intro=im.bundled_editorial_image('<p>Some tile information.</p>',e.plain,'tile')
        self.assertEqual(intro['target']['insert_at'],len('<p>Some tile information.</p>'))

    def test_tavily_is_additional_source_and_its_photos_are_vision_checked(self):
        target={'id':0,'heading':'Floor','text':'x'*100,'insert_at':100,'visual':'tile floor','query':'tile floor'}
        candidate={'kind':'pexels','title':'Tile floor','description':'tile floor',
                   'page':'https://www.pexels.com/photo/tile-floor-123/',
                   'thumb':'safe','artist':'Jane Smith'}
        with patch.dict(im.os.environ,{'TAVILY_API_KEY':'key','PEXELS_API_KEY':''}), \
             patch.object(im,'plan',return_value=target),patch.object(im,'discover_tavily_pexels',return_value=[candidate]), \
             patch.object(im,'discover_openverse',return_value=[]),patch.object(im,'discover',return_value=[]), \
             patch.object(im,'download_pexels',return_value=b'raw'),patch.object(im,'prepare',return_value=(b'webp',1024,683)):
            result=im.choose(self.ARTICLE,e.plain,None,lambda *_:{'accept':True,'alt':'A ceramic tile floor'})
        self.assertEqual(result['status'],'selected')
        self.assertTrue(any(x['provider']=='Tavily / Pexels' for x in result['report']['searches']))
        fig=im.figure(result['image'],'https://nirvanaport.com/wp-content/uploads/example.webp')
        self.assertIn('Jane Smith',fig)
        self.assertIn('Pexels',fig)

    def test_photo_directory_checks_source_page_and_cdn(self):
        slug='24869de9a0'
        media={'alt_text':'','caption':{'rendered':'<p>Ceramic tile with grout.</p>'},
               'media_details':{'sizes':{'large':{'width':1024,'height':683,
                 'source_url':'https://pd.w.org/2026/05/'+slug+'abc-1024x683.jpg'}}}}
        row={'link':'https://wordpress.org/photos/photo/'+slug+'/',
             '_embedded':{'wp:featuredmedia':[media],'author':[{'name':'Photo Maker'}]}}
        result=('https://wordpress.org/photos/wp-json/wp/v2/photos?search=tile',json.dumps([row]),{})
        with patch.object(im,'discover_photo_directory',side_effect=self.directory_patch.temp_original), \
             patch.object(im,'fetch',return_value=result):
            rows=im.discover_photo_directory('tile grout')
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['kind'],'wp_photos')
        self.assertEqual(rows[0]['description'],'Ceramic tile with grout.')
        self.assertEqual(rows[0]['artist'],'Photo Maker')
        self.assertEqual(im._photo_directory_url('https://pd.w.org.evil.test/2026/05/'+slug+'abc.jpg',slug),'')
        self.assertEqual(im._photo_directory_url('https://pd.w.org/2026/05/other.jpg',slug),'')
        fig=im.figure({'candidate':rows[0],'alt':'Ceramic tile with grout','width':1024,'height':683},
                      'https://nirvanaport.com/wp-content/uploads/example.webp')
        self.assertIn('WordPress Photo Directory',fig)
        self.assertNotIn('converted',fig)

    def test_photo_directory_is_searched_and_vision_checked(self):
        target={'id':0,'heading':'Grout','text':'x'*100,'insert_at':100,'visual':'tile grout','query':'tile grout'}
        candidate={'kind':'wp_photos','title':'Tile grout','description':'tile grout','thumb':'safe',
                   'page':'https://wordpress.org/photos/photo/24869de9a0/','artist':'Photo Maker'}
        self.directory_mock.return_value=[candidate]
        with patch.object(im,'plan',return_value=target),patch.object(im,'discover_openverse',return_value=[]), \
             patch.object(im,'discover',return_value=[]),patch.object(im,'download_photo_directory',return_value=b'raw'), \
             patch.object(im,'prepare',return_value=(b'webp',1024,683)):
            result=im.choose(self.ARTICLE,e.plain,None,lambda *_:{'accept':True,'alt':'Ceramic tile with grout'})
        self.assertEqual(result['status'],'selected')
        self.assertEqual(result['image']['candidate']['kind'],'wp_photos')

    def test_pexels_is_searched_if_configured_and_attributed(self):
        target={'id':0,'heading':'Floor','text':'x'*100,'insert_at':100,'visual':'tile floor','query':'tile floor'}
        candidate={'kind':'pexels','title':'Tile floor','description':'tile floor','thumb':'safe',
                   'page':'https://www.pexels.com/photo/tile-floor-123/','artist':'Photographer'}
        with patch.dict(im.os.environ,{'PEXELS_API_KEY':'fake-token'}),patch.object(im,'plan',return_value=target), \
             patch.object(im,'discover_pexels',return_value=[candidate]) as search,patch.object(im,'discover_openverse',return_value=[]), \
             patch.object(im,'discover',return_value=[]),patch.object(im,'download_pexels',return_value=b'raw'), \
             patch.object(im,'prepare',return_value=(b'webp',1200,800)):
            result=im.choose(self.ARTICLE,e.plain,None,lambda *_:{'accept':True,'alt':'A ceramic tile floor'})
        self.assertEqual(result['status'],'selected')
        search.assert_called_once_with('tile floor','fake-token')
        self.assertIn('Pexels',im.figure(result['image'],'https://nirvanaport.com/wp-content/uploads/example.webp'))
        self.assertNotIn('fake-token',json.dumps(result['report']))

    def test_pexels_rate_limit_is_not_retried_for_fallbacks(self):
        target={'id':0,'heading':'Floor','text':'x'*100,'insert_at':100,'visual':'tile floor','query':'tile floor'}
        with patch.dict(im.os.environ,{'PEXELS_API_KEY':'fake-token'}),patch.object(im,'plan',return_value=target), \
             patch.object(im,'discover_pexels',side_effect=ValueError('Pexels HTTP 429')) as search, \
             patch.object(im,'discover_openverse',return_value=[]),patch.object(im,'discover',return_value=[]):
            result=im.choose(self.ARTICLE,e.plain,None,lambda *_:None)
        self.assertEqual(search.call_count,1)
        self.assertEqual(result['report']['searches'][0]['error'],'Pexels HTTP 429')

    def test_vision_error_still_reports_overall_article_search_without_selecting(self):
        target={'id':0,'heading':'Grout','text':'x'*100,'insert_at':100,'visual':'tile grout',
                'query':'grout joint tile','general_query':'tiling installation'}
        candidate={'title':'File:Tile.jpg','description':'tile','thumb':'x','page':'file'}
        calls=[]
        def discover(query):
            calls.append(query)
            return [candidate] if query=='grout joint tile' else []
        with patch.object(im,'plan',return_value=target),patch.object(im,'discover_openverse',return_value=[]), \
             patch.object(im,'discover',side_effect=discover),patch.object(im,'download_thumbnail',return_value=b'raw'), \
             patch.object(im,'prepare',return_value=(b'webp',1200,800)):
            result=im.choose(self.ARTICLE,e.plain,None,lambda *_: (_ for _ in ()).throw(ValueError('vision unavailable')),required=True)
        self.assertEqual(result['status'],'needed_unavailable')
        self.assertEqual(calls[-3:],['tiling installation','ceramic tile floor','tile floor'])
        self.assertEqual(result['report']['checked'][0]['result'],'vision_error')

    def test_visual_screen_can_consider_four_candidates(self):
        target={'id':0,'heading':'Tile','text':'x'*100,'insert_at':100,'visual':'tile floor','query':'tile floor'}
        candidates=[{'title':'File:'+str(i)+'.jpg','description':'tile','thumb':'x','page':str(i)} for i in range(4)]
        count=[]
        def assess(*_):
            count.append(1)
            return {'accept':len(count)==4,'alt':'A ceramic tile floor'}
        with patch.object(im,'plan',return_value=target),patch.object(im,'discover_openverse',return_value=[]), \
             patch.object(im,'discover',return_value=candidates),patch.object(im,'download_thumbnail',return_value=b'raw'), \
             patch.object(im,'prepare',return_value=(b'webp',1200,800)):
            result=im.choose(self.ARTICLE,e.plain,None,assess)
        self.assertEqual(result['status'],'selected')
        self.assertEqual(len(count),4)

    def test_figure_has_local_source_alt_and_attribution(self):
        candidate={'candidate':{'title':'File:Example tile.jpg','artist':'Alice <script>evil</script>','page':'https://commons.wikimedia.org/wiki/File:Tile.jpg','license_name':'CC0','license_url':im.CC0},
                   'alt':'A tile and grout joint','width':1000,'height':800}
        out=im.figure(candidate,'https://nirvanaport.com/wp-content/uploads/2026/11/tile.webp')
        self.assertIn('alt="A tile and grout joint"',out);self.assertIn('Wikimedia Commons',out)
        self.assertNotIn('Example tile.jpg',out)
        self.assertNotIn('converted',out)
        self.assertNotIn('<script>',out)
        with self.assertRaises(ValueError): im.figure(candidate,'https://other.example/tile.webp')



class ImageAttachmentTests(unittest.TestCase):
    def setUp(self):
        self.content = '<p>Intro.</p><h2>Joint</h2><p>A grout joint visibly separates two tile edges.</p><h2>References</h2><p>'+e.SOURCE_NOTE+'</p><!-- '+e.MARKER+' -->'
        self.pos = self.content.index('</p>', self.content.index('<h2>Joint</h2>')) + 4
        self.post = {'id':5, 'author':4, 'status':'draft', 'title':{'raw':'Example'},
                     'content':{'raw':self.content}, 'slug':'example', 'featured_media':0,
                     'excerpt':{'raw':''}, 'categories':[], 'tags':[]}
        self.candidate={'target':{'insert_at':self.pos},'webp':b'webp bytes','width':1200,'height':800,
                        'alt':'Grout between adjacent tiles','candidate':{'artist':'A Photographer',
                        'page':'https://commons.wikimedia.org/wiki/File:Tile.jpg',
                        'license_name':'CC0','license_url':im.CC0}}
        self.media={'id':99,'source_url':'https://nirvanaport.com/wp-content/uploads/2026/11/tile.webp'}
        self.checked_media={**self.media,'post':5,'mime_type':'image/webp','alt_text':self.candidate['alt']}

    def test_invalid_placement_never_uploads(self):
        self.candidate['target']['insert_at']=0
        with patch.object(e,'upload_context_image',side_effect=AssertionError('must not upload')):
            with self.assertRaises(e.Stop): e.attach_context_image(self.post,self.content,4,self.candidate)

    def test_changed_saved_draft_never_uploads(self):
        with patch.object(e,'upload_context_image',side_effect=AssertionError('must not upload')):
            with self.assertRaises(e.Stop): e.attach_context_image(self.post,self.content+'changed',4,self.candidate)

    def test_accepted_image_is_placed_in_section_and_read_back(self):
        fig=im.figure(self.candidate,self.media['source_url'])
        content=self.content[:self.pos]+'\n'+fig+'\n'+self.content[self.pos:]
        saved={**self.post,'content':{'raw':content}}
        with patch.object(e,'upload_context_image',return_value=self.media), \
             patch.object(e,'current_post',side_effect=[self.post,self.post,saved]), \
             patch.object(e,'wp',side_effect=[{},self.checked_media,{}]) as wp:
            result=e.attach_context_image(self.post,self.content,4,self.candidate)
        self.assertEqual(e.raw(result),content)
        self.assertLess(content.index('<figure'),content.index('<h2>References'))
        self.assertTrue(any(args.args[0]=='/media/99' and args.args[1]['alt_text']==self.candidate['alt'] for args in wp.call_args_list))
        self.assertTrue(any(args.args[0]=='/posts/5' and args.args[1]['content']==content for args in wp.call_args_list))
        self.assertTrue(any(args.args[0]=='/media/99?context=edit' for args in wp.call_args_list))

    def test_unverified_media_never_enters_post_and_is_cleaned(self):
        for field,value in [('post',6),('alt_text','wrong'),('mime_type','image/jpeg'),('source_url','https://evil.example/x')]:
            with self.subTest(field=field),patch.object(e,'upload_context_image',return_value=self.media), \
                 patch.object(e,'current_post',side_effect=[self.post,self.post,self.post]), \
                 patch.object(e,'wp',side_effect=[{},{**self.checked_media,field:value},{}]) as wp:
                with self.assertRaises(e.Stop): e.attach_context_image(self.post,self.content,4,self.candidate)
                self.assertFalse(any(call.args[0]=='/posts/5' for call in wp.call_args_list))
                self.assertEqual(wp.call_args_list[-1].args[0],'/media/99?force=true')

    def test_changed_noncontent_field_prevents_media_cleanup(self):
        changed={**self.post,'featured_media':99}
        with patch.object(e,'upload_context_image',return_value=self.media), \
             patch.object(e,'current_post',side_effect=[self.post,self.post,changed]), \
             patch.object(e,'wp',side_effect=[e.Stop('failure')]) as wp:
            with self.assertRaises(e.Stop): e.attach_context_image(self.post,self.content,4,self.candidate)
        self.assertFalse(any('force=true' in call.args[0] for call in wp.call_args_list))

    def test_draft_changed_before_upload_never_creates_media(self):
        changed={**self.post,'content':{'raw':self.content+' changed'}}
        with patch.object(e,'current_post',return_value=changed), \
             patch.object(e,'upload_context_image',side_effect=AssertionError('must not upload')):
            with self.assertRaises(e.Stop): e.attach_context_image(self.post,self.content,4,self.candidate)

    def test_failed_placement_deletes_only_new_unused_media(self):
        with patch.object(e,'upload_context_image',return_value=self.media), \
             patch.object(e,'current_post',side_effect=[self.post,self.post,self.post]), \
             patch.object(e,'wp',side_effect=[e.Stop('failure'),{}]) as wp:
            with self.assertRaises(e.Stop): e.attach_context_image(self.post,self.content,4,self.candidate)
        self.assertEqual(wp.call_args_list[-1].args[0],'/media/99?force=true')
        self.assertEqual(wp.call_args_list[-1].kwargs['method'],'DELETE')

    def test_ambiguous_post_update_never_deletes_media(self):
        changed={**self.post,'content':{'raw':self.content+' changed'}}
        with patch.object(e,'upload_context_image',return_value=self.media), \
             patch.object(e,'current_post',side_effect=[self.post,changed,changed]), \
             patch.object(e,'wp') as wp:
            with self.assertRaises(e.Stop): e.attach_context_image(self.post,self.content,4,self.candidate)
        wp.assert_not_called()

    def test_real_wrapper_supplies_credential_lookup_to_vision(self):
        def chooser(article, plain, model, assess, **kwargs):
            verdict=assess({'heading':'Tile','text':'Text','visual':'Tile floor'},
                           {'title':'Tile','description':'Tile'},b'webp')
            return {'status':'selected' if verdict['accept'] else 'needed_unavailable'}
        def vision(*args, **kwargs):
            self.assertTrue(callable(kwargs['required']))
            self.assertEqual(kwargs['required']('GROQ_API_KEY'),'test-key')
            return {'accept':True,'alt':'A tile floor'}
        with patch.dict(e.os.environ,{'GROQ_API_KEY':'test-key'}), \
             patch.object(im,'choose',side_effect=chooser), \
             patch.object(im,'assess_with_groq',side_effect=vision):
            self.assertEqual(e.choose_context_image(self.content,required_image=True)['status'],'selected')

    def test_disabled_or_failed_vision_never_uploads(self):
        with patch.dict(e.os.environ,{'GROQ_API_KEY':''}), patch.object(e,'upload_context_image',side_effect=AssertionError('must not upload')):
            self.assertEqual(e.choose_context_image(self.content)['status'],'unknown')


class ImageHoldTests(unittest.TestCase):
    def test_image_draft_is_held_until_placement_succeeds(self):
        content='<p>Text.</p><p>'+e.SOURCE_NOTE+'</p><!-- '+e.MARKER+' -->'
        polished={'title':'Tile guide','seo_title':'Tile guide SEO','primary_keyword':'tile guide','meta_description':'Summary','slug':'tile-guide'}
        held={'id':5,'author':4,'status':'draft','title':{'raw':e.HOLD+'Tile guide'},
              'content':{'raw':content+'\n'+e.SEO_MARKER},'featured_media':0,'slug':'tile-guide'}
        with patch.object(e,'wp',return_value={'id':5}) as wp, \
             patch.object(e,'current_post',return_value=held), \
             patch.object(e,'set_and_verify_rankmath'),patch.object(e,'attach_context_image',side_effect=e.Stop('placement failed')), \
             patch.object(e,'wait_for_review') as review:
            with self.assertRaises(e.Stop): e.create_review_draft(polished,content,4,{'example':True})
        self.assertTrue(wp.call_args.args[1]['title'].startswith(e.HOLD))
        review.assert_not_called()

    def test_image_draft_released_only_after_verified_placement(self):
        content='<p>Text.</p><p>'+e.SOURCE_NOTE+'</p><!-- '+e.MARKER+' -->'
        polished={'title':'Tile guide','seo_title':'Tile guide SEO','primary_keyword':'tile guide','meta_description':'Summary','slug':'tile-guide'}
        held={'id':5,'author':4,'status':'draft','title':{'raw':e.HOLD+'Tile guide'},
              'content':{'raw':content+'\n'+e.SEO_MARKER},'featured_media':0,'slug':'tile-guide'}
        placed={**held,'content':{'raw':content+'\n'+e.SEO_MARKER+'<figure>image</figure>'}}
        released={**placed,'title':{'raw':'Tile guide'}}
        with patch.object(e,'wp',return_value={'id':5}) as wp, \
             patch.object(e,'current_post',side_effect=[held,placed,released]), \
             patch.object(e,'set_and_verify_rankmath'),patch.object(e,'read_rankmath',return_value=e.seo_values(polished)), \
             patch.object(e,'attach_context_image',return_value=placed), \
             patch.object(e,'wait_for_review') as review:
            e.create_review_draft(polished,content,4,{'example':True})
        self.assertEqual(wp.call_args_list[-1].args[1],{'title':'Tile guide'})
        review.assert_called_once_with(released)

if __name__=='__main__': unittest.main()
