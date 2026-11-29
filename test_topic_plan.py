import unittest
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

    def test_alternative_topic_when_sources_are_insufficient(self):
        first={'topic':'First tile question','queries':['one query']}
        alt={'topic':'Different tile question','queries':['different query']}
        sources=[{'url':'https://one.example'},{'url':'https://two.example'}]
        inventory=[{'title':'Existing topic'}]
        with patch.object(e,'fetch_topic_sources',side_effect=[[],sources]) as find, \
             patch.object(e,'choose_topic',return_value=alt) as choose,patch('builtins.print'):
            proposal,foundation,found=e.research_with_alternative(first,{'id':'first'},inventory,'{}')
        self.assertEqual(proposal,alt)
        self.assertIsNone(foundation)
        self.assertEqual(found,sources)
        self.assertEqual(find.call_count,2)
        self.assertIn('First tile question',choose.call_args.args[1][-1]['title'])

    def test_no_alternative_if_sources_sufficient_and_no_unverified_fallback(self):
        first={'topic':'First tile question','queries':['one query']}
        sources=[{'url':'https://one.example'},{'url':'https://two.example'}]
        with patch.object(e,'fetch_topic_sources',return_value=sources),patch.object(e,'choose_topic') as choose:
            proposal,foundation,found=e.research_with_alternative(first,{'id':'first'},[],'{}')
        self.assertEqual((proposal,foundation,found),(first,{'id':'first'},sources))
        choose.assert_not_called()
        with patch.object(e,'fetch_topic_sources',return_value=[]), \
             patch.object(e,'choose_topic',return_value={'topic':'Different tile question','queries':['query']}), \
             patch('builtins.print'),self.assertRaisesRegex(e.Stop,'either topic'):
            e.research_with_alternative(first,None,[],'{}')

    def test_only_empty_stock_openers_are_removed(self):
        article={'article_html':"<p>In conclusion, check the box label.</p>"
            "<p>It is important to note that results depend on the test.</p>"
            "<p>In today's fast-paced world, compare the reports.</p>"
            '<p>A result may not apply to a different finish.</p>'
            '<p><a href=\"https://example.com/\">In conclusion</a> remains linked.</p>'}
        out=e.remove_stock_openers(article)['article_html']
        self.assertIn('<p>Check the box label.</p>',out)
        self.assertIn('<p>Results depend on the test.</p>',out)
        self.assertIn('<p>Compare the reports.</p>',out)
        self.assertIn('<p>A result may not apply to a different finish.</p>',out)
        self.assertIn('<a href=\"https://example.com/\">In conclusion</a>',out)

    def test_missing_slug_uses_valid_draft_or_safe_title_slug(self):
        article={'title':'Rectified vs. Non‑Rectified Tiles'}
        self.assertEqual(e.restore_missing_slug(article,{'slug':'original-slug'})['slug'],'original-slug')
        self.assertEqual(e.restore_missing_slug(article,{'slug':'INVALID!'})['slug'],
                         'rectified-vs-non-rectified-tiles')
        self.assertEqual(e.restore_missing_slug({**article,'slug':'chosen'},{} )['slug'],'chosen')
        self.assertNotIn('slug',e.restore_missing_slug({'title':'***'},{}))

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
        quantity_urls={u for u,_ in e.curated_candidates(plan.FOUNDATIONS[3]['topic'])}
        self.assertIn('https://axolitiles.in/blog/how-many-tiles-do-i-need', quantity_urls)
        self.assertIn('https://www.ceramictileimports.com.au/blog/how-many-tiles-do-i-need/', quantity_urls)
        self.assertIn('https://www.tileamerica.com/trade/installers-builders/tile-pro-blog/don-t-come-up-short-pro-tile-ordering-guidelines-for-large-tiles', quantity_urls)
        self.assertTrue(all(e.trusted_research_url(u) for u in quantity_urls))
        self.assertFalse(e.trusted_research_url('https://axolitiles.in.evil.example/blog'))
        packing_urls={u for u,_ in e.curated_candidates(plan.FOUNDATIONS[4]['topic'])}
        self.assertFalse(quantity_urls.intersection(packing_urls))
        self.assertIn('https://www.lworldtiles.com/export/',packing_urls)
        self.assertIn('https://www.uvceramic.com/packing-details',packing_urls)
        self.assertIn('https://www.valenzaceramic.com/packing-details.html',packing_urls)
        self.assertTrue(all(e.trusted_research_url(u) for u in packing_urls))
        slip_urls={u for u,_ in e.curated_candidates('Interpreting Tile Slip-Resistance Ratings (R-Value)')}
        self.assertIn('https://www.gruppobardelli.com/en/pages/academy-antiscivolo',slip_urls)
        self.assertIn('https://www.ukslipresistance.org.uk/publication/meeting-standard-requirements/',slip_urls)
        self.assertTrue(all(e.trusted_research_url(u) for u in slip_urls))
        self.assertFalse(e.trusted_research_url('https://gruppobardelli.com.evil.example/'))
        grout_urls={u for u,_ in e.curated_candidates('Selecting the Right Grout Color for Different Tile Finishes and Formats')}
        self.assertIn('https://www.custombuildingproducts.com/grout-color-selector',grout_urls)
        self.assertIn('https://www.ardexamericas.com/grout/',grout_urls)
        self.assertTrue(all(e.trusted_research_url(u) for u in grout_urls))
        self.assertFalse(e.trusted_research_url('https://ardexamericas.com.evil.example/'))
        type_urls={u for u,_ in e.curated_candidates('Selecting Grout Color and Type for Tile Finishes')}
        self.assertIn('https://tcnatile.com/resource-center/faq/epoxy-mortar/',type_urls)
        self.assertTrue(e.trusted_research_url('https://tcnatile.com/resource-center/faq/epoxy-mortar/'))
        self.assertNotIn('https://tcnatile.com/resource-center/faq/epoxy-mortar/',grout_urls)
        self.assertNotIn('https://www.ardexamericas.com/grout/', {u for u,_ in e.curated_candidates('How to Seal Grout and Tile')})
        size_urls={u for u,_ in e.curated_candidates(plan.FOUNDATIONS[1]['topic'])}
        self.assertIn('https://www.crossville.com/learn/tile-basics/sizes-uniformity/',size_urls)
        self.assertIn('https://www.tileletter.com/tolerances-for-tile/',size_urls)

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
                return url,'[]',{}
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
            self.assertNotIn('<h2>References</h2>',content)
            self.assertNotIn('https://one.example/a',content)
            self.assertIn('<!-- '+e.SOURCE_NOTE+' -->',content)
            self.assertNotIn('<p>'+e.SOURCE_NOTE+'</p>',content)

    def test_product_links_are_verified_and_contextual_before_drafting(self):
        import json
        article={'title':plan.FOUNDATIONS[0]['topic'],'seo_title':'Matte vs glossy tile finishes',
                 'meta_description':'A comparison of tile finishes.','slug':'matte-vs-glossy',
                 'primary_keyword':'matte vs glossy','article_html':'<p>'+('freshword '*510)+'</p>'}
        assessment={'selected_indices':[0,1],'primary_indices':[0]}
        tiles=[{'title':'Relevant tile','permalink':'https://nirvanaport.com/tiles/relevant/',
                'description':'A matte tile description.'},
               {'title':'Redirected tile','permalink':'https://nirvanaport.com/tiles/redirect/',
                'description':'Not available.'},
               {'title':'External','permalink':'https://evil.example/track/','description':'Not allowed.'}]
        visited=[]
        def fetch(url,limit=240000):
            visited.append(url)
            if 'duckduckgo.com' in url:
                return url,'<a class="result-link" href="https://one.example/a">one</a><a class="result-link" href="https://two.example/b">two</a>',{}
            if 'wp-json/nirvana/v1/tiles' in url: return url,json.dumps(tiles),{}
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

if __name__=='__main__': unittest.main()

class PracticalSourceAndSiteTests(unittest.TestCase):
    def test_one_relevant_source_does_not_force_alternate_topic(self):
        proposal={'topic':'Grout color','queries':['grout']}
        sources=[{'url':'https://one.example/a','title':'Grout','text':'relevant'}]
        with patch.dict(e.os.environ,{'NIRVANA_SIMPLE_QA':'true'}), \
             patch.object(e,'fetch_topic_sources',return_value=sources),patch.object(e,'choose_topic') as choose:
            self.assertEqual(e.research_with_alternative(proposal,{'id':'x'},[],'{}'),(proposal,{'id':'x'},sources))
            choose.assert_not_called()

    def test_simple_generation_retains_sourced_product_data_without_references_list(self):
        import json
        topic=plan.FOUNDATIONS[0]['topic']
        link='https://nirvanaport.com/tiles/matte-sample/'
        tiles=[{'title':'Unrelated '+str(i),'permalink':f'https://nirvanaport.com/tiles/other-{i}/',
                'description':'Plain color.'} for i in range(7)]
        tiles.append({'title':'Matte Sample','permalink':link,'description':'A matte tile in a 60 × 60 cm format.',
                      'taxonomies':{'finish':['Matte']}})
        sources=[{'url':'https://credible.example/grout','title':'Grout','text':'Relevant factual source.'}]
        body='<p>Matte Sample is available in a 60 × 60 cm format. '+('originalword '*310)+'</p>'
        body+='<p>Explore <a href="'+link+'">Matte Sample</a>.</p>'
        article={'title':topic,'seo_title':'Tile finishes','meta_description':'A comparison of tile finishes.',
                 'slug':'tile-finishes','primary_keyword':'tile finishes','article_html':body}
        def fetch(url,limit=240000):
            if 'wp-json/nirvana/v1/tiles' in url: return url,json.dumps(tiles),{}
            return url,'<p>Public page text.</p>',{}
        with patch.dict(e.os.environ,{'NIRVANA_SIMPLE_QA':'true','NIRVANA_CONTEXT_IMAGES_ENABLED':'true'}), \
             patch.object(e,'choose_context_image',return_value={'status':'selected','image':{'vetted':True}}), \
             patch.object(e,'wp',return_value={'id':7}),patch.object(e,'wp_list',return_value=[]), \
             patch.object(e,'fetch_public',side_effect=fetch), \
             patch.object(e,'research_with_alternative',return_value=(plan.FOUNDATIONS[0],plan.FOUNDATIONS[0],sources)), \
             patch.object(e,'gemini',side_effect=[(json.dumps(x),{}) for x in [{'selected_indices':[0]},article,article,{'issues':[]}]]) as model, \
             patch.object(e,'check_article_topic'),patch.object(e,'image_required_after_two',return_value=False), \
             patch.object(e,'practical_claim_guard',side_effect=AssertionError('obsolete product guard used')), \
             patch.object(e,'verify_primary_identity',side_effect=AssertionError('extra identity pass used')), \
             patch.object(e,'create_review_draft') as review,patch('builtins.print'):
            e._generate_impl()
        content=review.call_args.args[1]
        self.assertIn('60 × 60 cm',content)
        self.assertIn(link,content)
        self.assertNotIn('<h2>References</h2>',content)
        self.assertNotIn('https://credible.example/grout',content)
        self.assertIn('<!-- '+e.SOURCE_NOTE+' -->',content)
        data=json.loads(model.call_args_list[1].args[0].rsplit('DATA:\n',1)[1])
        self.assertIn('Matte Sample',[x['title'] for x in data['verified_internal_products']])
        self.assertIn('A matte tile',str(data['verified_internal_products']))
        self.assertEqual(len(data['sources']),1)
        self.assertEqual(model.call_count,4)

    def test_topic_conflation_is_corrected_without_banning_comparisons(self):
        import json
        bad={'topic':'Selecting Tile Slip Resistance (PEI Rating) for Different Applications'}
        good={'topic':'Comparing Tile Abrasion and Slip Resistance','queries':['tile abrasion','tile slip']}
        with patch.object(e,'gemini',side_effect=[(json.dumps(bad),{}),(json.dumps(good),{})]) as model,patch('builtins.print'):
            self.assertEqual(e.choose_topic('Choose a tile topic',[]),good)
            self.assertEqual(model.call_count,2)
        e.check_topic_rating_confusion('PEI versus slip resistance: what is the difference?')

    def test_source_check_corrects_flagged_claim_and_rechecks(self):
        import json
        words='originalword '*310
        base={'title':'Tile slip resistance','seo_title':'Tile slip resistance',
              'meta_description':'Selecting a finish','slug':'tile-slip','primary_keyword':'tile slip',
              'article_html':'<p>R10 suits every shower. '+words+'</p>'}
        fixed={**base,'article_html':'<p>Check the appropriate test report. '+words+'</p>'}
        source=[{'url':'https://one.example/a','title':'Slip testing','text':'Test the particular application.'}]
        responses=[{'issues':[{'excerpt':'R10 suits every shower.','reason':'not supported'}]},fixed,{'issues':[]}]
        with patch.dict(e.os.environ,{'NIRVANA_SIMPLE_QA':'true'}), patch.object(e,'gemini',side_effect=[(json.dumps(x),{}) for x in responses]) as model:
            result=e.practical_source_review(base,source,[],[],[])
        self.assertEqual(result,fixed)
        self.assertEqual(model.call_count,3)
        self.assertIn('R10 suits every shower.',model.call_args_list[2].args[0])
        self.assertIn('rephrasing or moving an unsupported claim does not resolve it',model.call_args_list[2].args[0])

    def test_source_check_rejects_invalid_and_unresolved_issues(self):
        import json
        article={'title':'Tile finish','seo_title':'Tile finish','meta_description':'Tile finish',
                 'slug':'tile-finish','primary_keyword':'tile finish','article_html':'<p>'+('word '*310)+'</p>'}
        source=[{'url':'https://one.example/a','title':'Tile','text':'Source text.'}]
        for response in ({'issues':'bad'},{'issues':[{'excerpt':'','reason':'missing'}]},
                         {'issues':[{'excerpt':'x','reason':'r'*301}]}):
            with self.subTest(response=response),patch.object(e,'gemini',return_value=(json.dumps(response),{})):
                with self.assertRaisesRegex(e.Stop,'Invalid practical source check'):
                    e.practical_source_review(article,source,[],[],[])
        issue={'issues':[{'excerpt':'word word word','reason':'not supported'}]}
        with patch.dict(e.os.environ,{'NIRVANA_SIMPLE_QA':'true'}), patch.object(e,'gemini',side_effect=[(json.dumps(x),{}) for x in [issue,article,issue,article,issue]]):
            with self.assertRaisesRegex(e.Stop,'unresolved claims'):
                e.practical_source_review(article,source,[],[],[])

    def test_source_check_allows_second_correction_only_after_recheck(self):
        import json
        article={'title':'Tile finish','seo_title':'Tile finish','meta_description':'Tile finish',
                 'slug':'tile-finish','primary_keyword':'tile finish','article_html':'<p>'+('word '*310)+'</p>'}
        source=[{'url':'https://one.example/a','title':'Tile','text':'Source text.'}]
        a={'issues':[{'excerpt':'first issue','reason':'unsupported'}]}
        b={'issues':[{'excerpt':'second issue','reason':'unsupported'}]}
        responses=[a,article,b,article,{'issues':[]}]
        with patch.dict(e.os.environ,{'NIRVANA_SIMPLE_QA':'true'}), \
             patch.object(e,'gemini',side_effect=[(json.dumps(x),{}) for x in responses]) as model:
            self.assertEqual(e.practical_source_review(article,source,[],[],[]),article)
        self.assertEqual(model.call_count,5)
        self.assertIn('first issue',model.call_args_list[-1].args[0])
        self.assertIn('second issue',model.call_args_list[-1].args[0])

    def test_source_correction_repairs_verbatim_before_fact_recheck(self):
        import json
        copied='these fourteen words come directly from the source and should not appear unchanged in the article at all'
        base={'title':'Tile finish','seo_title':'Tile finish','meta_description':'Tile finish',
              'slug':'tile-finish','primary_keyword':'tile finish','article_html':'<p>'+('originalword '*240)+'</p>'}
        correction={**base,'article_html':'<p>'+copied+' '+('word '*230)+'</p>'}
        final={**base,'article_html':'<p>'+('differentword '*240)+'</p>'}
        source=[{'url':'https://one.example/a','title':'Tile','text':copied}]
        answers=[{'issues':[{'excerpt':'old claim','reason':'unsupported'}]},correction,
                 {'article_html':final['article_html']},{'issues':[]}]
        with patch.dict(e.os.environ,{'NIRVANA_SIMPLE_QA':'true'}), \
             patch.object(e,'gemini',side_effect=[(json.dumps(x),{}) for x in answers]) as model:
            self.assertEqual(e.practical_source_review(base,source,[],[],[]),final)
        self.assertEqual(model.call_count,4)
        self.assertIn('previous_issues',model.call_args_list[-1].args[0])

    def test_pei_sources_are_relevant_curated_and_allowed(self):
        urls={u for u,_ in e.curated_candidates('Understanding PEI Abrasion Ratings for Tile Durability')}
        self.assertIn('https://www.lworldtiles.com/pei-do-you-know-what-it-is-how-abrasion-resistance-determine',urls)
        self.assertIn('https://www.marazziusa.com/style-and-design/resources/test-results',urls)
        self.assertTrue(all(e.trusted_research_url(u) for u in urls))

    def test_practical_source_selection_validates_indices(self):
        import json
        sources=[{'url':'https://one.example/a','title':'One','text':'Fact'}]
        for response in ({'selected_indices':[1]}, {'selected_indices':['0']}, {'selected_indices':None}):
            with self.subTest(response=response),patch.object(e,'gemini',return_value=(json.dumps(response),{})):
                with self.assertRaisesRegex(e.Stop,'Invalid source assessment'):
                    e.select_practical_sources({'topic':'Tile'},sources)
        with patch.object(e,'gemini',return_value=(json.dumps({'selected_indices':[]}),{})):
            self.assertEqual(e.select_practical_sources({'topic':'Tile'},sources),[])

    def test_product_rating_requires_the_actual_product_record(self):
        products=[{'title':'Adrian Cream','description':'Glossy tile, 10 mm.'},
                  {'title':'Arena','description':'PEI 4, matte finish.'}]
        self.assertEqual(e.undocumented_product_ratings('<p>Adrian Cream is 10 mm thick.</p>',products),[])
        self.assertEqual(e.undocumented_product_ratings('<p>Arena has PEI 4.</p>',products),[])
        self.assertEqual(e.undocumented_product_ratings('<p>PEI 4 suits heavier traffic.</p>',products),[])
        issues=e.undocumented_product_ratings('<p>Adrian Cream may be available in PEI 4.</p>',products)
        self.assertEqual(len(issues),1)
        self.assertIn('does not document',issues[0]['reason'])

    def test_observed_slip_claims_are_screened_without_banning_r_values(self):
        self.assertTrue(e.known_slip_issues('<p>Matte finishes often provide better traction than glossy ones.</p>'))
        self.assertTrue(e.known_slip_issues('<p>For showers, look for an R11 or higher rating.</p>'))
        self.assertEqual(e.known_slip_issues('<p>R11 is a test classification. A matte finish alone does not determine slip resistance.</p>'),[])

    def test_source_check_retries_invalid_shape_once(self):
        import json
        article={'title':'Tile finish','seo_title':'Tile finish','meta_description':'Tile finish',
                 'slug':'tile-finish','primary_keyword':'tile finish','article_html':'<p>'+('word '*230)+'</p>'}
        source=[{'url':'https://one.example/a','title':'Tile','text':'Source text.'}]
        with patch.object(e,'gemini',side_effect=[(json.dumps({'issues':'wrong'}),{}),(json.dumps({'issues':[]}),{})]) as model:
            self.assertEqual(e.practical_source_review(article,source,[],[],[]),article)
        self.assertEqual(model.call_count,2)
