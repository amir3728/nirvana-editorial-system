import unittest
import json
from unittest.mock import patch
import editorial as e
import topic_plan as plan


def post(topic_id=None, title='Some topic', status='publish'):
    body=plan.topic_marker(topic_id) if topic_id else ''
    return {'status':status,'title':{'rendered':title},'content':{'rendered':body}}


class TopicPlanTests(unittest.TestCase):
    def setUp(self):
        import os
        env=patch.dict(os.environ,{'GROQ_API_KEY':''})
        env.start(); self.addCleanup(env.stop)
        e._model_requests=0; e._unavailable_providers.clear()

    def test_groq_only_used_on_generation_with_its_configured_key(self):
        import os
        with patch.dict(os.environ,{'GROQ_API_KEY':'placeholder','OPENROUTER_API_KEY':'placeholder'}), \
             patch.object(e,'_generation_free_only',True),patch.object(e,'groq_model',return_value=('{}',{})) as groq, \
             patch.object(e,'backup_model') as backup,patch.object(e,'primary_model') as primary,patch('builtins.print'):
            self.assertEqual(e.gemini('test',json_mode=True)[0],'{}')
            groq.assert_called_once();backup.assert_not_called();primary.assert_not_called()

    def test_groq_error_uses_free_fallback_without_primary(self):
        import os
        with patch.dict(os.environ,{'GROQ_API_KEY':'placeholder','OPENROUTER_API_KEY':'placeholder'}), \
             patch.object(e,'_generation_free_only',True),patch.object(e,'groq_model',side_effect=e.Stop('429')), \
             patch.object(e,'backup_model',return_value=('{}',{})) as backup,patch.object(e,'primary_model') as primary,patch('builtins.print'):
            self.assertEqual(e.gemini('test',json_mode=True)[0],'{}')
            self.assertTrue(backup.call_args.kwargs['model'].endswith(':free'));primary.assert_not_called()

    def test_smaller_groq_fallback_preserves_validation_and_model_allowlist(self):
        import os
        def response(prompt,**kwargs):
            if kwargs['model'] in ('openai/gpt-oss-120b','qwen/qwen3.8-27b'): raise e.Stop('HTTP 429')
            self.assertEqual(kwargs['model'],'openai/gpt-oss-20b')
            return '{"ok":true}',{}
        with patch.dict(os.environ,{'GROQ_API_KEY':'placeholder','OPENROUTER_API_KEY':''}),patch.object(e,'_generation_free_only',True),patch.object(e,'groq_model',side_effect=response) as model,patch('builtins.print'):
            self.assertEqual(e.gemini('test',json_mode=True)[0],'{"ok":true}')
            self.assertEqual(model.call_count,3)
        with patch.dict(os.environ,{'GROQ_API_KEY':'placeholder'}):
            with self.assertRaisesRegex(e.Stop,'Unsupported Groq free model'): e.groq_model('test',model='unknown-paid-model')

    def test_groq_model_has_bounded_json_request(self):
        import os,io,json
        response={'choices':[{'finish_reason':'stop','message':{'content':'{}'}}]}
        class FakeResponse:
            def __enter__(self): return io.StringIO(json.dumps(response))
            def __exit__(self,*args): pass
        with patch.dict(os.environ,{'GROQ_API_KEY':'placeholder'}),patch.object(e,'urlopen',return_value=FakeResponse()) as call:
            self.assertEqual(e.groq_model('hello',json_mode=True)[0],'{}')
            request=call.call_args.args[0];payload=json.loads(request.data)
            self.assertEqual(request.full_url,'https://api.groq.com/openai/v1/chat/completions')
            self.assertEqual(payload['model'],'openai/gpt-oss-120b')
            self.assertEqual(payload['response_format'],{'type':'json_object'})
            self.assertLessEqual(payload['max_completion_tokens'],1800)
            e.groq_model('audit',json_mode=True,reasoning=True)
            payload=json.loads(call.call_args.args[0].data)
            self.assertEqual(payload['response_format']['type'],'json_schema')
            self.assertTrue(payload['response_format']['json_schema']['strict'])

    def test_qwen_uses_reasoning_for_evidence_but_not_drafting(self):
        import os,io,json
        class Response:
            def __enter__(self):return io.StringIO(json.dumps({'choices':[{'finish_reason':'stop','message':{'content':'{}'}}]}))
            def __exit__(self,*args):pass
        with patch.dict(os.environ,{'GROQ_API_KEY':'placeholder'}),patch.object(e,'urlopen',return_value=Response()) as call:
            e.groq_model('draft',json_mode=True,model='qwen/qwen3.8-27b')
            self.assertEqual(json.loads(call.call_args.args[0].data)['reasoning_effort'],'none')
            e.groq_model('audit',json_mode=True,reasoning=True,model='qwen/qwen3.8-27b')
            payload=json.loads(call.call_args.args[0].data)
            self.assertEqual(payload['reasoning_effort'],'low');self.assertTrue(payload['response_format']['json_schema']['strict'])

    def test_topic_excerpt_avoids_early_navigation_and_stays_contiguous(self):
        text='Glossy navigation. '+('irrelevant filler '*500)+'Matte finish details. '+('relevant filler '*25)+'Glossy finish details. '+('unrelated filler '*500)
        excerpt=e.topic_excerpt(text,'Matte vs Glossy Tile Finishes: What Buyers Need to Know',limit=900)
        self.assertLessEqual(len(excerpt),900);self.assertIn(excerpt,text)
        self.assertIn('Matte finish details',excerpt);self.assertIn('Glossy finish details',excerpt)
        self.assertNotIn('Glossy navigation',excerpt)

    def test_trusted_research_domains_are_exact_and_https_only(self):
        for url in ('https://www.crossville.com/test','https://marazziusa.com/test','https://www.daltile.com/test'):
            self.assertTrue(e.trusted_research_url(url),url)
        for url in ('https://daltileusa.com/test','https://daltile.com.evil.example/test',
                    'https://evil-crossville.com/test','http://crossville.com/test',
                    'https://crossville.com@evil.example/test'):
            self.assertFalse(e.trusted_research_url(url),url)
        self.assertGreaterEqual(len(e.curated_candidates(plan.FOUNDATIONS[0]['topic'])),2)
        size_urls={u for u,_ in e.curated_candidates(plan.FOUNDATIONS[1]['topic'])}
        self.assertIn('https://www.crossville.com/learn/tile-basics/sizes-uniformity/',size_urls)
        self.assertIn('https://www.tileletter.com/tolerances-for-tile/',size_urls)
        quantity_urls={u for u,_ in e.curated_candidates(plan.FOUNDATIONS[3]['topic'])}
        self.assertIn('https://www.keope.com/en/magazine/tile-calculation-guide-tips',quantity_urls)
        self.assertIn('https://www.lavishceramics.com/how-to-calculate-tiles-for-floorings',quantity_urls)
        self.assertIn('https://spenzaceramics.com/tile-calculator-how-to-calculate-number-of-tiles/',quantity_urls)
        self.assertTrue(all(e.trusted_research_url(u) for u in quantity_urls))

    def test_free_generation_uses_specific_free_model_with_reasoning_disabled(self):
        import os
        result={'model':'test:free','choices':[{'finish_reason':'stop','message':{'content':'{}'}}]}
        with patch.dict(os.environ,{'OPENROUTER_API_KEY':'placeholder'}), \
             patch.object(e,'_generation_free_only',True),patch.object(e,'api',return_value=(result,{})) as call,patch('builtins.print'):
            e.backup_model('test',json_mode=True)
            payload=call.call_args.args[1]
            self.assertEqual(payload['model'],'dots-studio/dots-3-note-preview:free')
            self.assertEqual(payload['reasoning'],{'enabled':False})
            self.assertTrue(payload['provider']['require_parameters'])
            e.backup_model('audit',json_mode=True,reasoning=True)
            self.assertEqual(call.call_args.args[1]['reasoning'],{'effort':'low'})

    def test_generation_free_fallback_is_bounded_and_skips_failed_model(self):
        import os
        def fake(prompt,search=False,json_mode=False,model=None,reasoning=False):
            if model.startswith('dots-'): raise e.Stop('429')
            self.assertEqual(model,'google/gemma-4-31b-it:free')
            return ('{}',{})
        with patch.dict(os.environ,{'OPENROUTER_API_KEY':'placeholder'}),patch.object(e,'_generation_free_only',True), \
             patch.object(e,'backup_model',side_effect=fake) as backup,patch.object(e,'primary_model') as primary,patch('builtins.print'):
            e._model_requests=0; e._unavailable_providers.clear()
            e.gemini('test',json_mode=True);e.gemini('again',json_mode=True)
            self.assertEqual(backup.call_count,3)
            self.assertEqual(e._model_requests,3)
            primary.assert_not_called()
        e._unavailable_providers.clear()

    def test_only_unverified_simple_link_tags_are_removed(self):
        article={'article_html':'<p><a href="https://ok.example/">Allowed</a> '
                                '<a href="https://bad.example/">Keep text</a> '
                                '<a href="https://bad.example/" onclick="x">Unsafe attributes</a></p>'}
        cleaned=e.remove_unapproved_simple_links(article,['https://ok.example/'])['article_html']
        self.assertIn('<a href="https://ok.example/">Allowed</a>',cleaned)
        self.assertIn('Keep text',cleaned)
        self.assertNotIn('href="https://bad.example/">',cleaned)
        checker=e.ValidateHTML({'https://ok.example/'});checker.feed(cleaned)
        self.assertTrue(checker.bad)  # unusual links are still rejected, not sanitized open

    def test_evidence_audit_batches_preserve_completeness_and_global_ids(self):
        text=''.join('<p>Claim '+str(i)+'.</p>' for i in range(15))
        def all_rows(prompt,**kwargs):
            import json
            data=json.loads(prompt.split('DATA:\n',1)[1])
            return json.dumps({'blocks':[{'id':row['id'],'verdict':'nonfactual','evidence':[]} for row in data['blocks']]}),{}
        with patch.object(e,'gemini',side_effect=all_rows) as model,patch('builtins.print'):
            e.audit_article_evidence(text,[{'text':'source'}])
            self.assertEqual(model.call_count,3)
        def missing(prompt,**kwargs):
            import json
            data=json.loads(prompt.split('DATA:\n',1)[1]); rows=data['blocks']
            return json.dumps({'blocks':[{'id':r['id'],'verdict':'nonfactual','evidence':[]} for r in rows[:-1]]}),{}
        with patch.object(e,'gemini',side_effect=missing),patch('builtins.print'):
            with self.assertRaisesRegex(e.Stop,'incomplete'):e.audit_article_evidence(text,[{'text':'source'}])
        def unsupported(prompt,**kwargs):
            import json
            data=json.loads(prompt.split('DATA:\n',1)[1]);rows=data['blocks']
            return json.dumps({'blocks':[{'id':r['id'],'verdict':'unsupported' if r['text']=='Claim 13.' else 'nonfactual','evidence':[]} for r in rows]}),{}
        with patch.object(e,'gemini',side_effect=unsupported),patch('builtins.print'):
            with self.assertRaises(e.UnverifiedClaims) as caught:e.audit_article_evidence(text,[{'text':'source'}])
            self.assertEqual([r['id'] for r in caught.exception.audit['blocks'] if r['verdict']=='unsupported'],[13])

    def test_evidence_batch_requests_reasoning_and_all_ids(self):
        import json
        def answer(prompt,**kwargs):
            self.assertTrue(kwargs.get('reasoning'))
            self.assertIn('blocks array must contain all 2 entries',prompt)
            return json.dumps({'blocks':[{'id':i,'verdict':'nonfactual','evidence':[]} for i in range(2)]}),{}
        with patch.object(e,'gemini',side_effect=answer),patch('builtins.print'):
            e.audit_article_evidence('<p>First. Second.</p>',[{'text':'source'}])

    def test_groq_rate_retry_is_bounded(self):
        import os,io
        from urllib.error import HTTPError
        def rate_error(*args,**kwargs):
            raise HTTPError('https://api.groq.com/openai/v1/chat/completions',429,'rate',{'retry-after':'1'},io.BytesIO(b'private'))
        with patch.dict(os.environ,{'GROQ_API_KEY':'placeholder'}),patch.object(e,'urlopen',side_effect=rate_error) as call, \
             patch.object(e.time,'sleep') as sleep,patch('builtins.print'):
            with self.assertRaisesRegex(e.Stop,'HTTP 429'):e.groq_model('test')
            self.assertEqual(call.call_count,4);self.assertEqual(sleep.call_count,3)

    def test_first_topic_without_published_coverage(self):
        self.assertEqual(plan.next_foundation([])['id'],plan.FOUNDATIONS[0]['id'])

    def test_only_published_marker_advances_queue(self):
        first=plan.FOUNDATIONS[0]['id']
        self.assertEqual(plan.next_foundation([post(first,status='draft')])['id'],first)
        self.assertEqual(plan.next_foundation([post(first)])['id'],plan.FOUNDATIONS[1]['id'])

    def test_each_foundation_must_be_published_before_seo_phase(self):
        posts=[post(x['id']) for x in plan.FOUNDATIONS]
        self.assertIsNone(plan.next_foundation(posts))
        for n,item in enumerate(plan.FOUNDATIONS):
            self.assertEqual(plan.next_foundation(posts[:n])['id'],item['id'])

    def test_exact_legacy_title_counts_but_partial_title_does_not(self):
        first=plan.FOUNDATIONS[0]
        self.assertEqual(plan.next_foundation([post(title=first['topic'])])['id'],plan.FOUNDATIONS[1]['id'])
        self.assertEqual(plan.next_foundation([post(title='Matte tile')])['id'],first['id'])

    def test_malformed_marker_cannot_count(self):
        item=post();item['content']['rendered']='<!-- NIRVANA_TOPIC:tile-finishes-matte-glossy-extra -->'
        self.assertEqual(plan.next_foundation([item])['id'],plan.FOUNDATIONS[0]['id'])
        with self.assertRaises(ValueError): plan.topic_marker('bad -->')

    def test_old_duplicate_guard_still_rejects_near_match(self):
        with self.assertRaises(e.Stop):
            e.reject_near_duplicate(plan.FOUNDATIONS[0]['topic'],[{'title':plan.FOUNDATIONS[0]['topic']}])

    def test_generation_uses_only_free_router_and_restores_routing_state(self):
        import os
        def run(_):
            self.assertTrue(e._generation_free_only)
            self.assertEqual(e.gemini('test',json_mode=True)[0],'{"ok":true}')
        with patch.dict(os.environ,{'OPENROUTER_API_KEY':'placeholder'}), \
             patch.object(e,'_generate_impl',side_effect=run), \
             patch.object(e,'primary_model') as primary, \
             patch.object(e,'backup_model',return_value=('{"ok":true}',{})),patch('builtins.print'):
            e._model_requests=0; e._unavailable_providers.clear()
            e.generate(dry_run=True)
            primary.assert_not_called()
            self.assertFalse(e._generation_free_only)

    def test_generation_without_free_key_stops_instead_of_using_gemini(self):
        import os
        def run(_): return e.gemini('test')
        with patch.dict(os.environ,{'OPENROUTER_API_KEY':''}), \
             patch.object(e,'_generate_impl',side_effect=run),patch.object(e,'primary_model') as primary:
            e._model_requests=0; e._unavailable_providers.clear()
            with self.assertRaises(e.Stop): e.generate()
            primary.assert_not_called()
            self.assertFalse(e._generation_free_only)

    def test_generate_uses_first_topic_and_attaches_its_marker(self):
        import json
        article={'title':plan.FOUNDATIONS[0]['topic'],'seo_title':'Matte vs glossy tile finishes',
                 'meta_description':'A comparison of tile finishes.','slug':'matte-vs-glossy',
                 'primary_keyword':'matte vs glossy','article_html':'<p>'+('freshword '*510)+'</p>'}
        assessment={'selected_indices':[0,1],'primary_indices':[0]}
        responses=[assessment,article,article]
        def fetch(url,limit=240000):
            if 'duckduckgo.com' in url:
                return url,'<a class="result-link" href="https://one.example/a">one</a><a class="result-link" href="https://two.example/b">two</a>',{}
            if 'wp-json/nirvana/v1/tiles' in url:
                return url,'[]',{'X-WP-Total':'0','X-WP-TotalPages':'1'}
            return url,'<p>'+('substantive source text '*30)+'</p>',{}
        with patch.object(e,'trusted_research_url',return_value=True),patch.object(e,'wp',return_value={'id':7}),patch.object(e,'wp_list',return_value=[]), \
             patch.object(e,'fetch_public',side_effect=fetch),patch.object(e,'curated_candidates',return_value=[]), \
             patch.object(e,'gemini',side_effect=[(json.dumps(x),{}) for x in responses]) as model, \
             patch.object(e,'add_identity_context'),patch.object(e,'primary_candidates',return_value=[0]), \
             patch.object(e,'verify_primary_identity'),patch.object(e,'revise_if_verbatim',side_effect=lambda a,*args:a), \
             patch.object(e,'revise_unsupported_and_audit',side_effect=lambda a,*args:a), \
             patch.object(e,'create_quality_hold') as create,patch.object(e,'choose_topic') as choose,patch('builtins.print'):
            e.generate()
            choose.assert_not_called()
            self.assertEqual(model.call_count,3)
            self.assertIn(plan.topic_marker(plan.FOUNDATIONS[0]['id']),create.call_args.args[1])
            content=create.call_args.args[1]
            self.assertEqual(content.count(e.SOURCE_NOTE),1)
            self.assertGreater(content.index(e.SOURCE_NOTE),content.index('<h2>References</h2>'))

    def test_product_links_are_verified_and_contextual_before_drafting(self):
        import json
        article={'title':plan.FOUNDATIONS[0]['topic'],'seo_title':'Matte vs glossy tile finishes',
                 'meta_description':'A comparison of tile finishes.','slug':'matte-vs-glossy',
                 'primary_keyword':'matte vs glossy','article_html':'<p>'+('freshword '*510)+'</p>'}
        assessment={'selected_indices':[0,1],'primary_indices':[0]}
        tiles=[{'id':1,'title':'Relevant tile','permalink':'https://nirvanaport.com/tiles/relevant/',
                'description':'A matte tile description.'},
               {'id':2,'title':'Redirected tile','permalink':'https://nirvanaport.com/tiles/redirect/',
                'description':'Not available.'},
               {'id':3,'title':'External','permalink':'https://evil.example/track/','description':'Not allowed.'}]
        visited=[]
        def fetch(url,limit=240000):
            visited.append(url)
            if 'duckduckgo.com' in url:
                return url,'<a class="result-link" href="https://one.example/a">one</a><a class="result-link" href="https://two.example/b">two</a>',{}
            if 'wp-json/nirvana/v1/tiles' in url: return url,json.dumps(tiles),{'X-WP-Total':str(len(tiles)),'X-WP-TotalPages':'1'}
            if url.endswith('/tiles/redirect/'): return 'https://evil.example/landing','',{}
            return url,'<p>'+('substantive source text '*30)+'</p>',{}
        with patch.object(e,'trusted_research_url',return_value=True),patch.object(e,'wp',return_value={'id':7}),patch.object(e,'wp_list',return_value=[]), \
             patch.object(e,'fetch_public',side_effect=fetch),patch.object(e,'curated_candidates',return_value=[]), \
             patch.object(e,'gemini',side_effect=[(json.dumps(x),{}) for x in [assessment,article,article]]) as model, \
             patch.object(e,'add_identity_context'),patch.object(e,'primary_candidates',return_value=[0]), \
             patch.object(e,'verify_primary_identity'),patch.object(e,'revise_if_verbatim',side_effect=lambda a,*args:a), \
             patch.object(e,'revise_unsupported_and_audit',side_effect=lambda a,*args:a) as audit, \
             patch.object(e,'create_quality_hold'),patch('builtins.print'):
            e.generate()
            prompt=model.call_args_list[1].args[0]
            data=json.loads(prompt.rsplit('DATA:\n',1)[1])
            self.assertEqual([x['title'] for x in data['verified_internal_products']],['Relevant tile'])
            self.assertIn('https://nirvanaport.com/tiles/relevant/',data['allowed_links'])
            self.assertNotIn('https://evil.example/landing',data['allowed_links'])
            self.assertNotIn('https://evil.example/track/',visited)
            self.assertTrue(any('A matte tile description.' in x['text'] for x in audit.call_args.args[2]))

    def test_missing_marker_after_save_stops_without_notification(self):
        topic=plan.FOUNDATIONS[0]['id']
        held={'id':3,'author':7,'status':'draft','title':{'raw':e.HOLD+'Tile finishes'},
              'content':{'raw':'<p>Text</p><!-- '+e.MARKER+' -->'}}
        polished={'title':'Tile finishes','meta_description':'Description','slug':'tile-finishes'}
        content=held['content']['raw']+plan.topic_marker(topic)
        with patch.object(e,'wp',return_value={'id':3}),patch.object(e,'current_post',return_value=held),patch.object(e,'send') as notify:
            with self.assertRaisesRegex(e.Stop,'lost its topic marker'):
                e.create_quality_hold(polished,content,7)
            notify.assert_not_called()

    def test_preserved_marker_allows_held_draft_notification(self):
        topic=plan.FOUNDATIONS[0]['id']
        content='<p>Text</p><!-- '+e.MARKER+' -->'+plan.topic_marker(topic)
        held={'id':3,'author':7,'status':'draft','title':{'raw':e.HOLD+'Tile finishes'},'content':{'raw':content}}
        polished={'title':'Tile finishes','meta_description':'Description','slug':'tile-finishes'}
        with patch.object(e,'wp',return_value={'id':3}),patch.object(e,'current_post',return_value=held),patch.object(e,'send') as notify:
            e.create_quality_hold(polished,content,7)
            notify.assert_called_once()

    def test_queries_are_two_nonempty_strings_and_markers_unique(self):
        self.assertEqual(len({x['id'] for x in plan.FOUNDATIONS}),len(plan.FOUNDATIONS))
        for item in plan.FOUNDATIONS:
            self.assertEqual(len(item['queries']),2)
            self.assertTrue(all(isinstance(q,str) and 3<=len(q)<=150 for q in item['queries']))
            self.assertIn(item['id'],plan.topic_marker(item['id']))

class CatalogueContextTests(unittest.TestCase):
    def test_complete_paginated_catalogue_and_attribution(self):
        def fetch(url, limit=0):
            page = int(url.rsplit('=', 1)[1])
            ids = range(1, 51) if page == 1 else range(51, 54)
            return url, json.dumps([{'id': i, 'title': 'Tile '+str(i)} for i in ids]), {
                'X-WP-Total': '53', 'X-WP-TotalPages': '2'}
        with patch.object(e, 'fetch_public', side_effect=fetch) as mocked:
            records = e.catalogue_inventory()
        self.assertEqual(len(records), 53)
        self.assertEqual(mocked.call_count, 2)
        compact = e.compact_catalogue(records)
        self.assertEqual(compact[52]['title'], 'Tile 53')
        self.assertTrue(compact[52]['catalogue_source'].endswith('page=2'))

    def test_incomplete_inconsistent_and_duplicate_results_stop(self):
        cases = [
            ('[]', {}),
            ('[]', {'X-WP-Total':'1','X-WP-TotalPages':'1'}),
            ('not json', {'X-WP-Total':'0','X-WP-TotalPages':'1'}),
            (json.dumps([{'id':1},{'id':1}]), {'X-WP-Total':'2','X-WP-TotalPages':'1'}),
            (json.dumps([{'id':True}]), {'X-WP-Total':'1','X-WP-TotalPages':'1'}),
            ('[]', {'X-WP-Total':'0','X-WP-TotalPages':'11'}),
        ]
        for body, headers in cases:
            with self.subTest(body=body, headers=headers), patch.object(e,'fetch_public',side_effect=lambda url,limit:(url,body,headers)):
                with self.assertRaises(e.Stop): e.catalogue_inventory()
        with patch.object(e,'fetch_public',return_value=('https://other.example/', '[]', {'X-WP-Total':'0','X-WP-TotalPages':'1'})):
            with self.assertRaisesRegex(e.Stop,'redirected'): e.catalogue_inventory()
        def changing(url,limit=0):
            page=int(url.rsplit('=',1)[1])
            rows=[{'id':i} for i in range(1,51)] if page==1 else [{'id':51}]
            return url,json.dumps(rows),{'X-WP-Total':'51' if page==1 else '52','X-WP-TotalPages':'2'}
        with patch.object(e,'fetch_public',side_effect=changing):
            with self.assertRaises(e.Stop): e.catalogue_inventory()

    def test_all_product_terms_and_narrow_topic_selection(self):
        records=[]
        for i in range(1,10):
            tile={'id':i,'title':'Tile '+str(i),'permalink':e.SITE+'/tiles/'+str(i)+'/',
                  'description':'A selected design', 'factory':{'title':'Arya'},
                  'taxonomies':{'finish':['Matte'] if i==9 else ['Glossy'], 'thickness':['9 mm']},
                  'variants':[{'size':{'display_label':'60×120 cm'}}]}
            records.append((tile,e.SITE+'/wp-json/nirvana/v1/tiles?per_page=50&page=1'))
        compact=e.compact_catalogue(records)
        self.assertEqual(len(compact),9)
        self.assertEqual(compact[8]['sizes'],['60×120 cm'])
        self.assertEqual(compact[8]['factory'],'Arya')
        self.assertEqual(e.relevant_catalogue_links(compact,'Matte tile finish')[0]['title'],'Tile 9')
        self.assertEqual(len(e.relevant_catalogue_links(compact,'Matte tile finish')),6)



if __name__=='__main__': unittest.main()
