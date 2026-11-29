import unittest
from unittest.mock import patch
import editorial as e

class ResearchDiscoveryTests(unittest.TestCase):
    def test_tavily_discovery_filters_untrusted_results(self):
        result={'results':[{'url':'https://www.daltile.com/article/tiles','title':'Tile'},
                           {'url':'https://bad.example/','title':'Bad'}, {'title':'Missing URL'}]}
        with patch.dict(e.os.environ,{'TAVILY_API_KEY':'secret'}),patch.object(e,'api',return_value=(result,{})) as api:
            self.assertEqual(e.tavily_research_candidates('tile flooring'),[('https://www.daltile.com/article/tiles','Tile')])
            self.assertEqual(api.call_args.args[0],'https://api.tavily.com/search')
            self.assertNotIn('secret',str(api.call_args.args[1]))
    def test_tavily_unavailable_does_not_break_other_paths(self):
        with patch.dict(e.os.environ,{'TAVILY_API_KEY':'key'}),patch.object(e,'api',side_effect=e.Stop('offline')):
            self.assertEqual(e.tavily_research_candidates('tile floor'),[])
    def test_absent_key_makes_no_request(self):
        with patch.dict(e.os.environ,{'TAVILY_API_KEY':''}),patch.object(e,'api') as api:
            self.assertEqual(e.tavily_research_candidates('tile floor'),[])
            api.assert_not_called()

if __name__=='__main__': unittest.main()

class RankMathTests(unittest.TestCase):
    def setUp(self):
        self.p={'id':42,'author':7,'status':'draft','title':{'raw':e.HOLD+'Tile guide'},
                'content':{'raw':'<p>'+e.SOURCE_NOTE+'</p><!-- '+e.MARKER+' -->'+e.SEO_MARKER},
                'slug':'tile-guide','excerpt':{'raw':'Description'},'featured_media':0,'categories':[],'tags':[]}
        self.expected={'title':'SEO title','description':'Description','focus_keyword':'tile guide'}
        self.full={'post_id':42,**self.expected,'robots':['index','follow'],'canonical':'https://example.test/?p=42',
                   'og_title':'SEO title','og_description':'Description','twitter_title':'SEO title',
                   'twitter_description':'Description','seo_score':0}
    def test_write_and_independent_read(self):
        with patch.object(e,'rankmath_request',side_effect=[{},self.full]) as request:
            self.assertEqual(e.set_and_verify_rankmath(self.p,7,self.expected)['focus_keyword'],'tile guide')
        path,payload,method=request.call_args_list[0].args
        self.assertEqual(path,'rankmath/v1/updateMeta');self.assertEqual(method,'POST')
        self.assertEqual(payload['meta']['rank_math_focus_keyword'],'tile guide')
        self.assertIn('get-post-seo-meta/run?',request.call_args_list[1].args[0])
    def test_rank_math_entity_encoding_compares_rendered_text_not_raw_escaping(self):
        expected={'title':"Tile & Ceramic Buyer's Guide",'description':'Tile & stone','focus_keyword':'tile'}
        actual={'title':"Tile &amp; Ceramic Buyer's Guide",'description':'Tile &amp; stone','focus_keyword':'tile'}
        self.assertTrue(e.seo_matches(actual,expected))
        self.assertFalse(e.seo_matches({**actual,'focus_keyword':'other'},expected))
        self.assertEqual(e.seo_values({'seo_title':'Tile &amp; stone','meta_description':'Guide','primary_keyword':'tile'})['title'],'Tile & stone')
        with self.assertRaises(e.Stop):
            e.seo_values({'seo_title':'Tile &lt;script&gt;','meta_description':'Guide','primary_keyword':'tile'})

    def test_mismatch_and_denial_do_not_count_as_verified(self):
        wrong={**self.full,'focus_keyword':''}
        with patch.object(e,'rankmath_request',side_effect=[{},wrong]),self.assertRaises(e.Stop):
            e.set_and_verify_rankmath(self.p,7,self.expected)
        with patch.object(e,'rankmath_request',side_effect=e.Stop('denied')),self.assertRaises(e.Stop):
            e.set_and_verify_rankmath(self.p,7,self.expected)
    def test_never_write_unowned_published_or_unheld_post(self):
        import copy
        for change in ('other','publish','unheld','marker'):
            p=copy.deepcopy(self.p)
            if change=='other':p['author']=8
            if change=='publish':p['status']='publish'
            if change=='unheld':p['title']['raw']='Tile guide'
            if change=='marker':p['content']['raw']=p['content']['raw'].replace(e.SEO_MARKER,'')
            with self.subTest(change=change),patch.object(e,'rankmath_request') as req,self.assertRaises(e.Stop):
                e.set_and_verify_rankmath(p,7,self.expected)
            req.assert_not_called()
    def test_fingerprint_detects_seo_change_but_not_score(self):
        with patch.object(e,'rankmath_request',side_effect=[self.full,{**self.full,'seo_score':99},
                                                            {**self.full,'focus_keyword':'other'}]):
            first=e.review_fingerprint(self.p)
            self.assertEqual(first,e.review_fingerprint(self.p))
            self.assertNotEqual(first,e.review_fingerprint(self.p))
    def test_legacy_fingerprint_never_calls_rankmath(self):
        self.p['content']['raw']=self.p['content']['raw'].replace(e.SEO_MARKER,'')
        with patch.object(e,'rankmath_request') as req:
            self.assertEqual(e.review_fingerprint(self.p),e.fingerprint(self.p))
            req.assert_not_called()
    def test_seo_values_trim_harmless_surrounding_whitespace(self):
        values=e.seo_values({'seo_title':'  Tile guide  ','meta_description':' Useful guide ',
                             'primary_keyword':' tile guide '})
        self.assertEqual(values,{'title':'Tile guide','description':'Useful guide','focus_keyword':'tile guide'})

    def test_invalid_values_do_not_create_draft(self):
        polished={'title':'Example','slug':'example','seo_title':'','meta_description':'Description','primary_keyword':'tile'}
        with patch.object(e,'wp') as wp,self.assertRaises(e.Stop):
            e.create_review_draft(polished,e.SOURCE_NOTE+e.MARKER,7)
        wp.assert_not_called()
    def test_metadata_tampering_prevents_approval(self):
        self.p['title']['raw']='Tile guide'
        with patch.object(e,'rankmath_request',side_effect=[self.full,{**self.full,'focus_keyword':'changed'}]):
            sig=e.review_fingerprint(self.p)
            cb={'id':'cb','from':{'id':55},'message':{'chat':{'id':55,'type':'private'}},'data':f'p:42:{sig}'}
            with patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post',return_value=self.p), \
                 patch.object(e,'wp') as wp,patch.object(e,'send'),patch.object(e,'telegram'):
                e.callback(cb,7)
                wp.assert_not_called()

class AbsorptionScreenTests(unittest.TestCase):
    def test_flags_observed_unsubstantiated_example(self):
        article={'title':'Water Absorption (WTR)','meta_description':'Water absorption ratings determine whether a tile is suitable for wet areas.',
                 'article_html':'<p>Their low absorption helps keep water from reaching the substrate.</p><p>Use impervious tiles for exterior decks and shower floors.</p>'}
        issues=e.absorption_source_issues(article,[{'text':'Water absorption is a measurable property.'}])
        self.assertGreaterEqual(len(issues),4)
        self.assertTrue(any(x['excerpt']=='WTR' for x in issues))
    def test_flags_unverified_test_duration_and_universal_wet_area_claim(self):
        article={'title':'Absorption', 'article_html':'<p>Low water absorption is necessary for wet-area use.</p><p>The test takes 24-hour immersion.</p><p>Products that meet this limit can carry the PTCA certification mark.</p>'}
        issues=e.absorption_source_issues(article,[{'text':'A water absorption threshold.'}])
        self.assertGreaterEqual(len(issues),3)
        self.assertTrue(any('24-hour' in x['excerpt'] for x in issues))

    def test_supported_description_and_negated_suitability_not_flagged(self):
        article={'title':'Water absorption','meta_description':'Water absorption alone does not determine suitability.',
                 'article_html':'<p>Check the product test result and installation guidance.</p>'}
        self.assertEqual(e.absorption_source_issues(article,[{'text':'Water absorption is measurable.'}]),[])
    def test_remove_unverified_abbreviation_preserves_link_target(self):
        article={'title':'Water Absorption (WTR)', 'seo_title':'WTR guide',
                 'meta_description':'About WTR','primary_keyword':'WTR rating',
                 'article_html':'<p><a href="https://example.com/WTR">WTR</a> explained.</p>'}
        result=e.remove_unverified_wtr(article,[{'text':'absorption'}])
        self.assertEqual(result['title'],'Water Absorption')
        self.assertEqual(result['seo_title'],'water absorption guide')
        self.assertEqual(result['article_html'],'<p><a href="https://example.com/WTR">water absorption</a> explained.</p>')
        self.assertEqual(e.remove_unverified_wtr(article,[{'text':'WTR defined'}]),article)

    def test_abbreviation_allowed_if_source_explains_it(self):
        self.assertEqual(e.absorption_source_issues({'title':'WTR','article_html':''},[{'text':'WTR denotes a test result.'}]),[])
