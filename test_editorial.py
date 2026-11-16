import copy, os, sys, unittest
from unittest.mock import patch
sys.path.insert(0, __import__('os').path.dirname(__file__))
import editorial as e
from test_topic_plan import TopicPlanTests  # Run the topic-plan tests in existing CI.

POST={'id':13,'author':7,'status':'draft','title':{'raw':'Tile guidance'},'content':{'raw':'<p>Useful.</p><!-- '+e.MARKER+' -->'},'slug':'tile-guidance','excerpt':{'raw':'A guide'},'featured_media':0,'categories':[],'tags':[]}

def callback(action, post=POST, sender=55, sig=None):
    return {'id':'callback','from':{'id':sender},'message':{'chat':{'id':55,'type':'private'}},'data':f'{action}:13:{sig or e.fingerprint(post)}'}

class Tests(unittest.TestCase):
    def setUp(self):
        e._model_requests=0
        e._unavailable_providers.clear()
    def test_backup_not_called_when_primary_works(self):
        with patch.dict(os.environ,{'OPENROUTER_API_KEY':'test-placeholder'}),patch.object(e,'primary_model',return_value=('{"ok":true}',{})),patch.object(e,'backup_model') as backup:
            e.gemini('test',json_mode=True)
            backup.assert_not_called()
            self.assertEqual(e._model_requests,1)
    def test_primary_failure_uses_backup_without_waiting(self):
        with patch.dict(os.environ,{'OPENROUTER_API_KEY':'test-placeholder'}),patch.object(e,'primary_model',side_effect=e.Stop('Gemini returned HTTP 429')) as primary,patch.object(e,'backup_model',return_value=('{"ok":true}',{})) as backup:
            e.gemini('test',json_mode=True)
            e.gemini('next stage',json_mode=True)
            self.assertEqual(primary.call_count,1)
            self.assertEqual(backup.call_count,2)
            self.assertEqual(e._model_requests,3)
    def test_invalid_primary_json_uses_backup(self):
        with patch.dict(os.environ,{'OPENROUTER_API_KEY':'test-placeholder'}),patch.object(e,'primary_model',return_value=('invalid',{})),patch.object(e,'backup_model',return_value=('{"ok":true}',{})) as backup:
            e.gemini('test',json_mode=True)
            backup.assert_called_once()
    def test_no_backup_key_stops_safely(self):
        with patch.dict(os.environ,{'OPENROUTER_API_KEY':''}),patch.object(e,'primary_model',side_effect=e.Stop('primary unavailable')),patch.object(e,'backup_model') as backup:
            with self.assertRaises(e.Stop): e.gemini('test')
            backup.assert_not_called()
    def test_both_providers_fail_without_retry_loop(self):
        with patch.dict(os.environ,{'OPENROUTER_API_KEY':'test-placeholder'}),patch.object(e,'primary_model',side_effect=e.Stop('primary unavailable')) as primary,patch.object(e,'backup_model',side_effect=e.Stop('backup unavailable')) as backup:
            for _ in range(2):
                with self.assertRaises(e.Stop): e.gemini('test')
            primary.assert_called_once(); backup.assert_called_once()
    def test_grounding_never_replaced_with_ungrounded_backup(self):
        with patch.dict(os.environ,{'OPENROUTER_API_KEY':'test-placeholder'}),patch.object(e,'primary_model',side_effect=e.Stop('primary unavailable')),patch.object(e,'backup_model') as backup:
            with self.assertRaises(e.Stop): e.gemini('test',search=True)
            backup.assert_not_called()
    def test_request_budget_stops_before_network(self):
        e._model_requests=e.MAX_MODEL_REQUESTS
        with patch.object(e,'primary_model') as primary:
            with self.assertRaises(e.Stop): e.gemini('test')
            primary.assert_not_called()
    def test_backup_request_is_free_router_only(self):
        response={'choices':[{'finish_reason':'stop','message':{'content':'{"ok":true}'}}]}
        with patch.dict(os.environ,{'OPENROUTER_API_KEY':'test-placeholder'}),patch.object(e,'api',return_value=(response,{})) as request:
            e.backup_model('test',json_mode=True)
            payload=request.call_args.args[1]
            self.assertEqual(payload['model'],'openrouter/free')
            self.assertNotIn('models',payload)
            self.assertNotIn('plugins',payload)
            self.assertEqual(payload['response_format'],{'type':'json_object'})
            self.assertEqual(payload['provider'],{'require_parameters':True})
    def test_backup_plain_text_does_not_require_json_capability(self):
        response={'choices':[{'finish_reason':'stop','message':{'content':'plain text'}}]}
        with patch.dict(os.environ,{'OPENROUTER_API_KEY':'test-placeholder'}),patch.object(e,'api',return_value=(response,{})) as request:
            self.assertEqual(e.backup_model('test')[0],'plain text')
            self.assertNotIn('response_format',request.call_args.args[1])
            self.assertNotIn('provider',request.call_args.args[1])
    def test_backup_parameter_requirement_never_bypasses_json_validation(self):
        response={'choices':[{'finish_reason':'stop','message':{'content':'malformed-json'}}]}
        with patch.dict(os.environ,{'OPENROUTER_API_KEY':'test-placeholder'}),patch.object(e,'primary_model',side_effect=e.Stop('offline')),patch.object(e,'api',return_value=(response,{})),patch('builtins.print'):
            with self.assertRaisesRegex(e.Stop,'Invalid AI JSON'): e.gemini('test',json_mode=True)
    def test_backup_finish_reason_is_reported_without_output(self):
        response={'choices':[{'finish_reason':'length','message':{'content':'untrusted response'}}]}
        with patch.dict(os.environ,{'OPENROUTER_API_KEY':'test-placeholder'}),patch.object(e,'api',return_value=(response,{})):
            with self.assertRaisesRegex(e.Stop,'finish reason: length'): e.backup_model('test',json_mode=True)
    def test_unexpected_finish_reason_is_sanitized(self):
        response={'choices':[{'finish_reason':'untrusted-secret-text','message':{}}]}
        with patch.dict(os.environ,{'OPENROUTER_API_KEY':'test-placeholder'}),patch.object(e,'api',return_value=(response,{})):
            with self.assertRaises(e.Stop) as caught: e.backup_model('test')
            self.assertIn('other or missing',str(caught.exception));self.assertNotIn('untrusted-secret-text',str(caught.exception))
    def test_openrouter_http_error_reports_only_allowlisted_type(self):
        from urllib.error import HTTPError
        import io, json
        body={'error':{'message':'private body should never appear','metadata':{'error_type':'context_length_exceeded','raw':'private prompt'}}}
        err=HTTPError('https://openrouter.ai/api/v1/chat/completions',400,'Bad Request',{},io.BytesIO(json.dumps(body).encode()))
        with patch.object(e,'urlopen',side_effect=err):
            with self.assertRaises(e.Stop) as caught: e.api('https://openrouter.ai/api/v1/chat/completions',{})
        self.assertIn('HTTP 400 (type: context_length_exceeded)',str(caught.exception))
        self.assertNotIn('private',str(caught.exception))
    def test_openrouter_http_error_never_echoes_untrusted_type(self):
        from urllib.error import HTTPError
        import io, json
        for body in ({'error':{'metadata':{'error_type':'untrusted-secret'}}}, {'error':{'metadata':None}}, 'bad-json'):
            raw=body if isinstance(body,str) else json.dumps(body)
            err=HTTPError('https://openrouter.ai/api/v1/chat/completions',400,'Bad Request',{},io.BytesIO(raw.encode()))
            with patch.object(e,'urlopen',side_effect=err):
                with self.assertRaises(e.Stop) as caught: e.api('https://openrouter.ai/api/v1/chat/completions',{})
            self.assertEqual(str(caught.exception),'OpenRouter returned HTTP 400')
    def test_groq_retries_only_json_validation_failure_without_logging_body(self):
        import io, json
        from urllib.error import HTTPError
        body={'error':{'code':'json_validate_failed','failed_generation':'private-generated-text'}}
        err=HTTPError('https://api.groq.com/openai/v1/chat/completions',400,'Bad Request',{},io.BytesIO(json.dumps(body).encode()))
        result={'choices':[{'finish_reason':'stop','message':{'content':'{"ok":true}'}}]}
        response=__import__('unittest').mock.MagicMock();response.__enter__.return_value=io.BytesIO(json.dumps(result).encode())
        with patch.dict(os.environ,{'GROQ_API_KEY':'test-placeholder'}),patch.object(e,'urlopen',side_effect=[err,response]) as network,patch('builtins.print') as output:
            self.assertEqual(e.groq_model('private-prompt',json_mode=True)[0],'{"ok":true}')
            self.assertEqual(network.call_count,2)
            self.assertNotIn('private-generated-text',str(output.call_args_list))
        err=HTTPError('https://api.groq.com/openai/v1/chat/completions',400,'Bad Request',{},io.BytesIO(b'{"error":{"code":"untrusted-secret"}}'))
        with patch.dict(os.environ,{'GROQ_API_KEY':'test-placeholder'}),patch.object(e,'urlopen',side_effect=err) as network:
            with self.assertRaises(e.Stop) as caught: e.groq_model('private-prompt',json_mode=True)
            self.assertEqual(network.call_count,1); self.assertNotIn('untrusted-secret',str(caught.exception))

    def test_backup_usage_logs_only_bounded_numeric_metadata(self):
        response={'usage':{'prompt_tokens':123,'completion_tokens':456,'completion_tokens_details':{'reasoning_tokens':400},'secret':'never-log-me'},'choices':[{'finish_reason':'length','message':{'content':'private-generated-text'}}]}
        with patch.dict(os.environ,{'OPENROUTER_API_KEY':'test-placeholder'}),patch.object(e,'api',return_value=(response,{})),patch('builtins.print') as output:
            with self.assertRaises(e.Stop): e.backup_model('private-prompt')
        printed=' '.join(str(c) for c in output.call_args_list)
        for expected in ('prompt_tokens','completion_tokens','reasoning_tokens','visible_characters','123','456','400'): self.assertIn(expected,printed)
        for secret in ('never-log-me','private-generated-text','private-prompt','test-placeholder'): self.assertNotIn(secret,printed)
    def test_backup_usage_rejects_untrusted_values(self):
        response={'usage':{'prompt_tokens':True,'completion_tokens':'injected-secret','completion_tokens_details':{'reasoning_tokens':-1}},'choices':[{'message':{'content':None}}]}
        with patch('builtins.print') as output: e.log_backup_usage(response); output.assert_not_called()
    def test_bounded_context_preserves_complete_json_and_evidence(self):
        json=__import__('json'); data={'site':{'name':'کاشی'},'sources':[{'text':'exact evidence'}],'allowed_links':['https://example.org/']}
        encoded=e.bounded_context(data,1000,'Article'); self.assertEqual(json.loads(encoded),data)
    def test_bounded_context_fails_closed_not_partial_json(self):
        data={'site':'x'*100,'sources':[{'text':'evidence'}],'allowed_links':['https://example.org/']}
        with self.assertRaisesRegex(e.Stop,'Article context exceeds safe size limit'): e.bounded_context(data,50,'Article')
        self.assertEqual(__import__('json').loads(e.bounded_context(data,1000,'Article')),data)
    def test_bounded_context_limit_is_inclusive(self):
        json=__import__('json'); data={'text':'کاشی'}; size=len(json.dumps(data,ensure_ascii=False))
        self.assertEqual(json.loads(e.bounded_context(data,size,'Topic')),data)
        with self.assertRaises(e.Stop): e.bounded_context(data,size-1,'Topic')
    def test_fingerprint_changes_after_edit(self):
        p=copy.deepcopy(POST); p['content']['raw']+='changed'
        self.assertNotEqual(e.fingerprint(p),e.fingerprint(POST))
    def test_wrong_person_cannot_publish(self):
        with patch.object(e,'chat_id',return_value=55), patch.object(e,'wp') as write:
            e.callback(callback('a',sender=33),7)
            write.assert_not_called()
    def test_changed_post_cannot_publish(self):
        p=copy.deepcopy(POST); p['content']['raw']+='changed'
        with patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post',return_value=p),patch.object(e,'wp') as write,patch.object(e,'send') as send:
            e.callback(callback('a'),7)
            write.assert_not_called(); send.assert_called_once()
    def test_held_post_cannot_publish(self):
        p=copy.deepcopy(POST); p['title']['raw']=e.HOLD+p['title']['raw']
        with patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post',return_value=p),patch.object(e,'wp') as write,patch.object(e,'send'):
            e.callback(callback('a',post=p),7); write.assert_not_called()
        with self.assertRaises(e.Stop): e.wait_for_review(p)
    def test_other_authors_never_publish(self):
        p=copy.deepcopy(POST); p['author']=9
        with patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post',return_value=p),patch.object(e,'wp') as write,patch.object(e,'send'):
            e.callback(callback('a',post=p),7); write.assert_not_called()
    def test_old_rejection_button_is_disabled(self):
        with patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post',return_value=POST),patch.object(e,'wp') as write,patch.object(e,'send'),patch.object(e,'telegram'):
            e.callback(callback('r'),7)
            write.assert_not_called()
    def test_old_approval_button_never_publishes(self):
        with patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post') as post,patch.object(e,'wp') as write,patch.object(e,'send') as send,patch.object(e,'telegram'):
            e.callback(callback('a'),7)
            post.assert_not_called(); write.assert_not_called()
            self.assertIn('غیرفعال',send.call_args.args[0])
    def test_evidence_blocks_cover_headings_paragraphs_and_cells(self):
        parser=e.EvidenceBlocks(); parser.feed('<h2>Topic</h2><p>A <strong>fact</strong>.</p><ul><li>Detail</li></ul><table><tr><td>Cell</td></tr></table>')
        self.assertEqual([b['text'] for b in parser.blocks],['Topic','A fact .','Detail','Cell'])
    def test_evidence_audit_requires_exact_quotes_and_complete_blocks(self):
        blocks=[{'id':0,'text':'Fact'}, {'id':1,'text':'Heading'}]
        sources=[{'text':'This is a sufficiently long exact source quotation about facts.'}]
        ok={'blocks':[{'id':0,'verdict':'supported','evidence':[{'source_index':0,'quote':'sufficiently long exact source quotation'}]}, {'id':1,'verdict':'nonfactual','evidence':[]}]}
        e.verify_evidence_audit(blocks,sources,ok)
        variants=[]
        bad=copy.deepcopy(ok); bad['blocks'][0]['evidence'][0]['quote']='made up evidence not in the excerpt'; variants.append(bad)
        bad=copy.deepcopy(ok); bad['blocks'][0]['verdict']='unsupported'; variants.append(bad)
        bad=copy.deepcopy(ok); bad['blocks'][0]['evidence']=[]; variants.append(bad)
        bad=copy.deepcopy(ok); bad['blocks'][1]['id']=0; variants.append(bad)
        bad=copy.deepcopy(ok); bad['blocks'].pop(); variants.append(bad)
        bad=copy.deepcopy(ok); bad['blocks'][0]['evidence'][0]['source_index']=1; variants.append(bad)
        for item in variants:
            with self.assertRaises(e.Stop): e.verify_evidence_audit(blocks,sources,item)
    def test_public_url_blocks_special_and_mixed_dns_addresses(self):
        def hosts(*addresses):
            return [(e.socket.AF_INET,e.socket.SOCK_STREAM,6,'',(address,443)) for address in addresses]
        for addresses in (('127.0.0.1',),('10.0.0.1',),('224.0.0.1',),('ff02::1',),('93.184.216.34','127.0.0.1'),('93.184.216.34','224.0.0.1')):
            with self.subTest(addresses=addresses),patch.object(e.socket,'getaddrinfo',return_value=hosts(*addresses)):
                self.assertFalse(e.public_url('https://example.test/'))
        with patch.object(e.socket,'getaddrinfo',return_value=hosts('93.184.216.34')):
            self.assertTrue(e.public_url('https://example.test/'))
        with patch.object(e.socket,'getaddrinfo',return_value=[]):
            self.assertFalse(e.public_url('https://example.test/'))
    def test_bing_result_parser_decodes_urls_and_ignores_nonresults(self):
        import base64
        url='https://example.com/technical-guide'; token=base64.urlsafe_b64encode(url.encode()).decode().rstrip('=')
        parser=e.BingResultLinks();parser.feed('<h2><a href="https://ads.example/">ad</a></h2><li class="b_algo"><h2><a href="https://www.bing.com/ck/a?u=a1'+token+'">Useful <b>guide</b></a></h2></li>')
        self.assertEqual(parser.links,[(url,'Useful  guide')])
        self.assertEqual(e.decode_bing_url('https://www.bing.com/ck/a?u=bad'),'')
    def test_research_results_interleave_and_deduplicate(self):
        groups=[[('https://a.example/1','a'),('https://b.example/2','b')],[('https://a.example/1','dup'),('https://c.example/3','c')],[('https://d.example/4','d'),('https://nirvanaport.com/a','self')]]
        self.assertEqual([u for u,_ in e.interleave_candidates(groups)],['https://a.example/1','https://d.example/4','https://b.example/2','https://c.example/3'])
    def test_curated_sources_are_topic_matched_not_global(self):
        self.assertEqual(len(e.curated_candidates('Understanding Tile Caliber and Shade Variation')),3)
        self.assertEqual(len(e.curated_candidates('Rectified and Calibrated Tile Explained')),2)
        self.assertEqual(len(e.curated_candidates('Tile Calibration and Rectification Processes')),2)
        self.assertEqual(len(e.curated_candidates('Tile Calibration and Dimensional Tolerances in Large-Format Porcelain')),2)
        self.assertEqual(e.curated_candidates('Calibrated industrial instruments'),[])
        self.assertEqual(e.curated_candidates('Porcelain Tile Water Absorption'),[])
        self.assertEqual(e.topic_search_anchor('Understanding Calibrated Tile for Buyers'),'Calibrated Tile')
    def test_duplicate_topic_can_retry_once_but_not_repeat(self):
        json=__import__('json'); rows=[{'title':'Porcelain Tile Specifications: A Practical Buyer’s Guide'}]
        repeated={'topic':'Interpreting Porcelain Tile Technical Specifications'}; good={'topic':'Choosing Tile Size and Finish'}
        with patch.object(e,'gemini',side_effect=[(json.dumps(repeated),{}),(json.dumps(good),{})]) as model,patch('builtins.print'):
            self.assertEqual(e.choose_topic('brief',rows),good);self.assertEqual(model.call_count,2)
        with patch.object(e,'gemini',side_effect=[(json.dumps(repeated),{}),(json.dumps(repeated),{})]) as model,patch('builtins.print'):
            with self.assertRaises(e.Stop):e.choose_topic('brief',rows)
            self.assertEqual(model.call_count,2)
    def test_identity_link_stays_on_first_party_host(self):
        body='<a href="https://evil.example/about">about</a><a href="/about-us/">About us</a>'
        self.assertEqual(e.first_party_company_page('https://example.com/technical',body),'https://example.com/about-us/')
        self.assertEqual(e.first_party_company_page('https://example.com/technical','<a href="https://evil.example/about">About</a>'),'')
    def test_identity_quote_can_come_from_first_party_profile_only(self):
        json=__import__('json');sources=[{'text':'The technical product sizing evidence appears right here.','identity_text':'Our company manufactures ceramic tile in its own factory.'}]
        c={'candidates':[{'source_index':0,'role':'manufacturer','identity_quote':'Our company manufactures ceramic tile','relevance_quote':'The technical product sizing evidence appears right here.'}]}
        with patch.object(e,'gemini',return_value=(json.dumps(c),{})),patch('builtins.print'):
            self.assertEqual(e.verify_primary_identity([0],sources),[0])
    def test_primary_identity_needs_exact_identity_and_relevance(self):
        json=__import__('json');sources=[{'text':'This manufacturer makes porcelain tiles and publishes product dimensional data.'}]
        candidate={'candidates':[{'source_index':0,'role':'manufacturer','identity_quote':'This manufacturer makes porcelain tiles','relevance_quote':'publishes product dimensional data.'}]}
        with patch.object(e,'gemini',return_value=(json.dumps(candidate),{})),patch('builtins.print'):
            self.assertEqual(e.verify_primary_identity([0],sources),[0])
        candidate['candidates'][0]['identity_quote']='a wholly fabricated manufacturer identity quotation'
        with patch.object(e,'gemini',return_value=(json.dumps(candidate),{})):
            with self.assertRaises(e.Stop):e.verify_primary_identity([0],sources)
        with patch.object(e,'gemini',return_value=('{"candidates":[]}',{})):
            with self.assertRaises(e.Stop):e.verify_primary_identity([0],sources)
    def test_identity_verification_receives_actual_topic(self):
        json=__import__('json');source={'text':'A manufacturer produces tiles with reliably measured dimensions.'}
        row={'source_index':0,'role':'manufacturer','identity_quote':'A manufacturer produces tiles','relevance_quote':'tiles with reliably measured dimensions.'}
        with patch.object(e,'gemini',return_value=(json.dumps({'candidates':[row]}),{})) as model,patch('builtins.print'):
            e.verify_primary_identity([0],[source],'Sizing for tile orders')
            self.assertIn('Sizing for tile orders',model.call_args.args[0])
    def test_invalid_primary_candidate_does_not_erase_independently_verified_one(self):
        json=__import__('json');sources=[{'text':'A manufacturer produces tiles with reliably measured dimensions.'},{'text':'Retailer page only.'}]
        data={'candidates':[{'source_index':1,'role':'manufacturer','identity_quote':'A wholly fabricated publisher identity','relevance_quote':'A wholly fabricated product explanation'}, {'source_index':0,'role':'manufacturer','identity_quote':'A manufacturer produces tiles','relevance_quote':'tiles with reliably measured dimensions.'}]}
        with patch.object(e,'gemini',return_value=(json.dumps(data),{})),patch('builtins.print'):
            self.assertEqual(e.verify_primary_identity([0,1],sources),[0])
    def test_sparse_primary_indices_are_locally_numbered_and_mapped_back(self):
        json=__import__('json')
        sources=[{'text':'Unselected retailer description unrelated to the topic.'},
                 {'text':'The first manufacturer produces ceramic tiles with measured dimensions.'},
                 {'text':'The second manufacturer makes porcelain tiles with calibrated dimensions.'}]
        rows=[{'source_index':0,'role':'manufacturer','identity_quote':'The first manufacturer produces ceramic tiles','relevance_quote':'with measured dimensions.'},
              {'source_index':1,'role':'manufacturer','identity_quote':'The second manufacturer makes porcelain tiles','relevance_quote':'with calibrated dimensions.'}]
        with patch.object(e,'gemini',return_value=(json.dumps({'candidates':rows}),{})) as model,patch('builtins.print'):
            self.assertEqual(e.verify_primary_identity([1,2],sources),[1,2])
            data=json.loads(model.call_args.args[0].split('DATA:\n',1)[1])
            self.assertEqual(data['candidate_indices'],[0,1])
            self.assertEqual([s['source_index'] for s in data['sources']],[0,1])
            self.assertEqual(data['sources'][0]['text'],sources[1]['text'])
        # A genuine quote from another candidate is not evidence for this one.
        rows[0]['identity_quote']=rows[1]['identity_quote']
        with patch.object(e,'gemini',return_value=(json.dumps({'candidates':[rows[0]]}),{})),patch('builtins.print'):
            with self.assertRaises(e.Stop):e.verify_primary_identity([1,2],sources)
    def test_invalid_primary_indices_fail_closed(self):
        for indices in ([],[True],[1],[0,0],[-1]):
            with self.assertRaises(e.Stop):e.verify_primary_identity(indices,[{'text':'source'}])
    def test_primary_candidates_add_only_selected_first_party_context(self):
        sources=[{'identity_text':'first-party context'}, {'identity_text':'unselected context'}, {'text':'other selected'}]
        self.assertEqual(e.primary_candidates([2],[0,2],sources),[0,2])
        self.assertEqual(e.primary_candidates([],[2],sources),[])
    def test_primary_identity_format_retry_is_bounded_and_exact(self):
        json=__import__('json');sources=[{'text':'A manufacturer produces tiles with reliably measured dimensions.'}]
        good={'candidates':[{'source_index':0,'role':'manufacturer','identity_quote':'A manufacturer produces tiles','relevance_quote':'tiles with reliably measured dimensions.'}]}
        with patch.object(e,'gemini',return_value=(json.dumps(good['candidates'][0]),{})) as model,patch('builtins.print'):
            self.assertEqual(e.verify_primary_identity([0],sources),[0]);self.assertEqual(model.call_count,1)
        with patch.object(e,'gemini',side_effect=[('{"wrong":[]}',{}),(json.dumps(good),{})]) as model,patch('builtins.print'):
            self.assertEqual(e.verify_primary_identity([0],sources),[0]);self.assertEqual(model.call_count,2)
        with patch.object(e,'gemini',return_value=('{"candidates":[]}',{})) as model,patch('builtins.print'):
            with self.assertRaises(e.Stop):e.verify_primary_identity([0],sources)
            self.assertEqual(model.call_count,2)
    def test_risky_absolute_and_unverified_wording_is_blocked(self):
        for text in ['A perfectly flat substrate is required.', 'This guarantees success.', 'Ask about our production capabilities.', 'use the same production lot or caliber']:
            with self.assertRaises(e.Stop):e.risky_wording_check('<p>'+text+'</p>')
        e.risky_wording_check('<p>Check the manufacturer’s requirements for flatness and caliber.</p>')
    def test_production_batch_conflation_and_seo_promise_are_blocked(self):
        for text in ['Calibration ensures tiles within a specific production batch are consistent.',
                     'Use the same caliber group, as mixing different production lots can lead to alignment issues.',
                     'Learn how to ensure a successful installation.',
                     'Learn the differences to ensure dimensional consistency and successful installation.',
                     'Learn the differences to ensure precise grout lines and successful installations.',
                     'Professional installation requires a level surface.',
                     'Every piece in a production batch shares the same dimensions.',
                     'Use the same production lot to maintain consistency in shade and caliber.']:
            with self.assertRaises(e.Stop): e.risky_wording_check(text)
        e.risky_wording_check('Confirm the caliber and production lot separately with the supplier.')
    def test_wording_feedback_uses_fixed_safe_categories(self):
        text='Every tile has the same dimensions. Installation requires a level surface.'
        self.assertEqual(e.risky_wording_categories(text),['level_surface_requirement','identical_tile_dimensions'])
        with self.assertRaisesRegex(e.Stop,'level_surface_requirement,identical_tile_dimensions'):
            e.risky_wording_check(text)
        self.assertNotIn(text,','.join(e.risky_wording_categories(text)))
    def test_article_minimum_is_500_words_and_metadata_is_screened(self):
        base={'title':'t','seo_title':'s','meta_description':'m','slug':'slug','primary_keyword':'k'}
        with self.assertRaisesRegex(e.Stop,'minimum 500'):
            e.validate_article({**base,'article_html':'<p>'+('word '*499)+'</p>'},[])
        article={**base,'article_html':'<p>'+('word '*500)+'</p>'};e.validate_article(article,[])
        with self.assertRaises(e.Stop):e.validate_article({**article,'meta_description':'Learn how to ensure successful installation.'},[])
    def test_evidence_audit_splits_prose_into_separate_claim_units(self):
        parser=e.EvidenceBlocks(); parser.feed('<h2>Guide</h2><p>First claim. Second claim is 1.5 mm. Third claim!</p>')
        units=e.audit_claim_units(parser.blocks)
        self.assertEqual([x['text'] for x in units],['Guide','First claim.','Second claim is 1.5 mm.','Third claim!'])
        self.assertEqual([x['id'] for x in units],list(range(4)))
        self.assertEqual([x['context_id'] for x in units],[0,1,1,1])
    def test_evidence_audit_includes_parent_context_for_pronouns(self):
        source={'text':'A sufficiently long source quotation about a claim.'}
        result={'blocks':[{'id':0,'verdict':'nonfactual','evidence':[]},{'id':1,'verdict':'nonfactual','evidence':[]}]}
        with patch.object(e,'gemini',return_value=(__import__('json').dumps(result),{})) as model,patch('builtins.print'):
            e.audit_article_evidence('<p>First sentence. This follows.</p>',[source])
            prompt=model.call_args.args[0]
            self.assertIn('parent_context',prompt);self.assertIn('First sentence. This follows.',prompt)
            self.assertIn('context_id',prompt)
    def test_evidence_audit_rejects_a_missing_sentence(self):
        source={'text':'A sufficiently long source quotation for the first claim.'}
        audit={'blocks':[{'id':0,'verdict':'supported','evidence':[{'source_index':0,'quote':source['text']}]}]}
        with patch.object(e,'gemini',return_value=(__import__('json').dumps(audit),{})),patch('builtins.print'):
            with self.assertRaisesRegex(e.Stop,'incomplete'):
                e.audit_article_evidence('<p>First claim. Second claim.</p>',[source])
    def test_originality_gate_blocks_long_exact_source_spans(self):
        passage='one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen'
        with self.assertRaises(e.Stop):e.originality_check('<p>'+passage+'</p>',[{'text':'prefix '+passage+' suffix'}])
        e.originality_check('<p>one two three four five six seven eight nine ten eleven twelve thirteen but different</p>',[{'text':passage}])
    def test_originality_feedback_identifies_overlapping_article_words(self):
        passage='one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen'
        matches=e.originality_matches('<p>'+passage+'</p>',[{'text':'unrelated'},{'text':passage}])
        self.assertEqual(matches,[{'source_index':1,'matched_words':'one two three four five six seven eight nine ten eleven twelve thirteen fourteen'}])
        self.assertEqual(e.originality_matches('<p>different text</p>',[{'text':passage}]),[])
    def test_originality_feedback_does_not_weaken_recheck(self):
        json=__import__('json'); passage='one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen'
        article={'title':'t','seo_title':'s','meta_description':'m','slug':'slug','primary_keyword':'k','article_html':'<p>'+passage+(' word'*510)+'</p>'}
        with patch.object(e,'gemini',return_value=(json.dumps(article),{})) as model,patch('builtins.print'):
            with self.assertRaises(e.Stop): e.revise_if_verbatim(article,[{'text':passage}],'context',[])
            self.assertIn('one two three four five six seven eight nine ten eleven twelve thirteen fourteen',model.call_args.args[0])
            self.assertEqual(model.call_count,2)
    def test_originality_rewrite_excludes_source_context(self):
        import json
        passage='one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen'
        article={'title':'t','seo_title':'s','meta_description':'m','slug':'slug','primary_keyword':'k','article_html':'<p>'+passage+(' word'*510)+'</p>'}
        revised={'article_html':'<p>'+('originalword '*510)+'</p>'}
        with patch.object(e,'gemini',return_value=(json.dumps(revised),{})) as model, patch.dict(e.os.environ,{'NIRVANA_SIMPLE_QA':'true'}), patch('builtins.print'):
            e.revise_if_verbatim(article,[{'text':passage}],'SECRET_SOURCE_CONTEXT_SENTINEL',[])
            self.assertNotIn('SECRET_SOURCE_CONTEXT_SENTINEL',model.call_args.args[0])
            self.assertIn('at least 300 substantive words',model.call_args.args[0])
    def test_rewrite_feedback_includes_wording_when_source_overlap_also_exists(self):
        json=__import__('json'); passage='one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen'
        article={'title':'t','seo_title':'s','meta_description':'m','slug':'slug','primary_keyword':'k','article_html':'<p>'+passage+' This guarantees success. '+('word '*510)+'</p>'}
        body='<p>'+('originalword '*510)+'</p>'
        with patch.object(e,'gemini',return_value=(json.dumps({'article_html':body}),{})) as model,patch('builtins.print'):
            e.revise_if_verbatim(article,[{'text':passage}],'context',[])
            self.assertIn('guarantee',model.call_args.args[0]);self.assertIn('one two three four',model.call_args.args[0])
    def test_verbatim_rewrite_is_bounded_and_rechecked(self):
        json=__import__('json'); passage='one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen'
        article={'title':'t','seo_title':'s','meta_description':'m','slug':'slug','primary_keyword':'k','article_html':'<p>'+passage+(' word'*510)+'</p>'}
        revised={**article,'article_html':'<p>'+('originalword '*510)+'</p>'}
        with patch.object(e,'gemini',return_value=(json.dumps(revised),{})) as model,patch('builtins.print'):
            self.assertEqual(e.revise_if_verbatim(article,[{'text':passage}],'context',[]),revised);self.assertEqual(model.call_count,1)
        with patch.object(e,'gemini',return_value=(json.dumps(article),{})) as model,patch('builtins.print'):
            with self.assertRaises(e.Stop):e.revise_if_verbatim(article,[{'text':passage}],'context',[])
            self.assertEqual(model.call_count,2)
    def test_originality_rewrite_keeps_existing_metadata(self):
        json=__import__('json'); passage='one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen'
        article={'title':'Original','seo_title':'Original SEO','meta_description':'Original description','slug':'original-slug','primary_keyword':'original keyword','article_html':'<p>'+passage+(' word'*510)+'</p>'}
        body='<p>'+('originalword '*510)+'</p>'
        for answer in ({'article_html':body},{'article_html':body,'slug':'unwanted-changed-slug','seo_title':'Changed'}):
            with patch.object(e,'gemini',return_value=(json.dumps(answer),{})) as model,patch('builtins.print'):
                revised=e.revise_if_verbatim(article,[{'text':passage}],'context',[])
                self.assertEqual(revised,{**article,'article_html':body});self.assertEqual(model.call_count,1)
                self.assertIn('only article_html',model.call_args.args[0]);self.assertIn('balanced HTML tags p,h2,h3',model.call_args.args[0])
    def test_originality_rewrite_requires_body_and_does_not_reuse_old_text(self):
        json=__import__('json'); passage='one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen'
        article={'title':'Original','seo_title':'Original SEO','meta_description':'Description','slug':'original-slug','primary_keyword':'k','article_html':'<p>'+passage+(' word'*510)+'</p>'}
        for answer in ({'slug':'x'},{'article_html':''},{'article_html':None}):
            with patch.object(e,'gemini',return_value=(json.dumps(answer),{})),patch('builtins.print'):
                with self.assertRaisesRegex(e.Stop,'omitted article_html'):e.revise_if_verbatim(article,[{'text':passage}],'context',[])
    def test_practical_guard_blocks_unverified_site_and_vague_example_claims(self):
        bad = [
            'Most suppliers, including Nirvana, structure their inventory around whole cartons.',
            'Use the Nirvana Calculator to automate this step with selected tile formats.',
            'Our team can provide a tailored estimate.',
            'Consult the product page for exact carton coverage.',
            'You need a certain number of cartons.',
            'Tiles are sold in whole cartons.',
            'Tiles are typically sold by the carton, not by the square metre.',
            'Large-format tiles also increase waste.',
            'Selecting a glossy marble-look option such as <a href="https://nirvanaport.com/tiles/afson-beige/">Afson Beige</a>.',
        ]
        for text in bad:
            with self.subTest(text=text), self.assertRaises(e.Stop):
                e.practical_claim_guard('<p>'+text+'</p>')
        e.practical_claim_guard('<p>Contact Nirvana with project questions.</p>')
    def test_near_duplicate_topic_is_blocked(self):
        rows=[{'title':'Porcelain Tile Specifications: A Practical Buyer’s Guide'}]
        with self.assertRaises(e.Stop): e.reject_near_duplicate('Interpreting Porcelain Tile Technical Specifications',rows)
        e.reject_near_duplicate('Choosing Tile Size and Finish for Your Project',rows)
        with self.assertRaises(e.Stop): e.reject_near_duplicate('',rows)
    def test_article_topic_gate_blocks_observed_duplicate_and_drift(self):
        inventory=[{'title':'Porcelain Tile Technical Specifications: A Practical Buyer Guide'}]
        topic='Tile Calibration and Dimensional Tolerances in B2B Procurement'
        with self.assertRaisesRegex(e.Stop,'too similar'):
            e.check_article_topic({'title':'Understanding Porcelain Tile Specifications: A Practical Buyer’s Guide'},topic,inventory)
        with self.assertRaisesRegex(e.Stop,'drifted'):
            e.check_article_topic({'title':'Choosing Tile Colors for Interiors'},topic,inventory)
        e.check_article_topic({'title':'Rectified vs Calibrated Porcelain: A Practical Guide'},topic,inventory)
        e.check_article_topic({'title':'Tile Dimensional Tolerance for Buyers'},topic,inventory)
    def test_article_topic_gate_missing_or_uncheckable_title_stops(self):
        for article,topic in (({},'Tile calibration'),({'title':'Color and Style'},'Tile porcelain ceramic')):
            with self.assertRaises(e.Stop): e.check_article_topic(article,topic,[])
    def test_generate_blocks_draft_title_drift_before_editor_or_create(self):
        json=__import__('json')
        proposal={'topic':'Tile Calibration and Dimensional Tolerances','queries':['relevant manufacturer test','relevant standards test']}
        answers=[proposal, {'selected_indices':[0,1],'primary_indices':[0]}, {'candidates':[{'source_index':0,'role':'manufacturer','identity_quote':'substantive source text substantive source text','relevance_quote':'substantive source text substantive source text'}]}, {'title':'Color and Style for Interiors'}]
        def fetch(url,limit=240000):
            if 'duckduckgo.com' in url: return url, '<a class="result-link" href="https://one.example/a">one</a><a class="result-link" href="https://two.example/b">two</a>', {}
            if 'wp-json/nirvana/v1/tiles' in url:return url,'[]',{'X-WP-Total':'0','X-WP-TotalPages':'1'}
            return url,'<p>'+('substantive source text '*30)+'</p>',{}
        with patch.object(e,'trusted_research_url',return_value=True),patch.object(e,'next_foundation',return_value=None),patch.object(e,'wp',return_value={'id':7}) as wp,patch.object(e,'wp_list',return_value=[]),patch.object(e,'fetch_public',side_effect=fetch),patch.object(e,'gemini',side_effect=[(json.dumps(a),{}) for a in answers]) as model,patch.object(e,'create_quality_hold') as create,patch.object(e,'send') as send,patch('builtins.print'):
            with self.assertRaisesRegex(e.Stop,'drifted'): e.generate(dry_run=True)
            self.assertEqual(model.call_count,4);create.assert_not_called();send.assert_not_called()
    def test_dry_run_bypasses_held_draft_without_writing_or_sending(self):
        held=copy.deepcopy(POST); held['title']['raw']=e.HOLD+'Held'
        article={'title':'Test','seo_title':'Test','meta_description':'Description','slug':'test-topic','primary_keyword':'test','rationale':'reason','article_html':'<p>'+('word '*510)+'</p>'}
        answers=[{'topic':'Test','queries':['relevant manufacturer test','relevant standards test']}, {'selected_indices':[0,1],'primary_indices':[0]}, {'candidates':[{'source_index':0,'role':'manufacturer','identity_quote':'substantive source text substantive source text','relevance_quote':'substantive source text substantive source text'}]}, article, article, article]
        def fetch(url,limit=240000):
            if 'duckduckgo.com' in url:
                return url, '<a class="result-link" href="https://one.example/a">one</a><a class="result-link" href="https://two.example/b">two</a>', {}
            if 'wp-json/nirvana/v1/tiles' in url: return url,'[]',{'X-WP-Total':'0','X-WP-TotalPages':'1'}
            return url, '<p>'+('substantive source text '*30)+'</p>', {}
        def list_posts(kind,status='publish',author=None): return [held] if status=='draft' else []
        with patch.object(e,'trusted_research_url',return_value=True),patch.object(e,'next_foundation',return_value=None),patch.object(e,'wp',return_value={'id':7}) as wp,patch.object(e,'wp_list',side_effect=list_posts),patch.object(e,'fetch_public',side_effect=fetch),patch.object(e,'gemini',side_effect=[(__import__('json').dumps(a),{}) for a in answers]),patch.object(e,'audit_article_evidence'),patch.object(e,'create_quality_hold') as create,patch.object(e,'send') as send,patch('builtins.print'):
            e.generate(dry_run=True)
            create.assert_not_called(); send.assert_not_called(); wp.assert_called_once_with('/users/me?context=edit')
    def test_readonly_dry_run_only_excludes_same_marked_held_topic(self):
        import topic_plan as plan
        foundation=plan.FOUNDATIONS[0]
        held=copy.deepcopy(POST);held['title']['raw']=e.HOLD+foundation['topic'];held['content']['raw']+='\n'+plan.topic_marker(foundation['id'])
        other=copy.deepcopy(POST);other['title']['raw']=e.HOLD+'Other topic'
        def fetch(url,limit=240000):
            if 'wp-json/nirvana/v1/tiles' in url:return url,'[]',{'X-WP-Total':'0','X-WP-TotalPages':'1'}
            return url,'<p>Blog available</p>',{}
        def posts(kind,status='publish',author=None):return [held,other] if status=='draft' else []
        with patch.object(e,'wp',return_value={'id':7}) as wp,patch.object(e,'wp_list',side_effect=posts),patch.object(e,'fetch_public',side_effect=fetch),patch.object(e,'reject_near_duplicate',side_effect=e.Stop('test stop')) as check,patch.object(e,'send') as send,patch('builtins.print'):
            with self.assertRaises(e.Stop):e.generate(dry_run=True)
            inventory=check.call_args.args[1]
            self.assertEqual([x['title'] for x in inventory],[e.HOLD+'Other topic'])
            wp.assert_called_once_with('/users/me?context=edit');send.assert_not_called()
        with patch.object(e,'wp',return_value={'id':7}) as wp,patch.object(e,'wp_list',return_value=[held,other,copy.deepcopy(other)]),patch.object(e,'send') as send,patch.object(e,'fetch_public') as fetch,patch('builtins.print'):
            e.generate(dry_run=False);send.assert_called_once();fetch.assert_not_called();wp.assert_called_once()

    def test_readonly_dry_run_skips_review_ready_foundation_drafts(self):
        import topic_plan as plan
        published=copy.deepcopy(POST)
        published['status']='publish'; published['title']['raw']=plan.FOUNDATIONS[0]['topic']
        pending=copy.deepcopy(POST)
        pending['title']['raw']=plan.FOUNDATIONS[1]['topic']
        pending['content']['raw']+=plan.topic_marker(plan.FOUNDATIONS[1]['id'])
        def fetch(url,limit=240000):
            if 'wp-json/nirvana/v1/tiles' in url:return url,'[]',{'X-WP-Total':'0','X-WP-TotalPages':'1'}
            return url,'<p>Blog available</p>',{}
        def posts(kind,status='publish',author=None):
            return [pending] if status=='draft' else ([published] if kind=='posts' else [])
        with patch.object(e,'wp',return_value={'id':7}) as wp,patch.object(e,'wp_list',side_effect=posts), \
             patch.object(e,'fetch_public',side_effect=fetch), \
             patch.object(e,'reject_near_duplicate',side_effect=e.Stop('test stop')) as check, \
             patch.object(e,'send') as send,patch('builtins.print'):
            with self.assertRaises(e.Stop):e.generate(dry_run=True)
            self.assertEqual(check.call_args.args[0],plan.FOUNDATIONS[2]['topic'])
            wp.assert_called_once_with('/users/me?context=edit')
            send.assert_not_called()

    def test_unsupported_article_revision_requires_full_reaudit(self):
        json=__import__('json'); article={'title':'Test','seo_title':'Test','meta_description':'Description','slug':'test-topic','primary_keyword':'test','article_html':'<p>'+('oldword '*510)+'</p>'}
        revised={**article,'article_html':'<p>'+('newword '*510)+'</p>'}
        issue=e.UnverifiedClaims({'blocks':[{'id':0,'verdict':'unsupported'}]},[{'id':0,'text':'old claim'}])
        with patch.object(e,'audit_article_evidence',side_effect=[issue,None]) as audit,patch.object(e,'gemini',return_value=(json.dumps(revised),{})) as model,patch('builtins.print'):
            self.assertEqual(e.revise_unsupported_and_audit(article,[],[],'context',[]),revised);self.assertEqual(audit.call_count,2)
            self.assertIn('UNSUPPORTED UNITS',model.call_args.args[0]);self.assertIn('old claim',model.call_args.args[0])
        with patch.object(e,'audit_article_evidence',side_effect=[issue,issue]) as audit,patch.object(e,'gemini',return_value=(json.dumps(revised),{})),patch('builtins.print'):
            with self.assertRaises(e.Stop):e.revise_unsupported_and_audit(article,[],[],'context',[])
            self.assertEqual(audit.call_count,2)
    def test_evidence_revision_rechecks_wording_before_reaudit(self):
        json=__import__('json')
        article={'title':'Test','seo_title':'Test','meta_description':'Description','slug':'test-topic','primary_keyword':'test','article_html':'<p>'+('oldword '*510)+'</p>'}
        risky={**article,'article_html':'<p>perfect '+('newword '*510)+'</p>'}
        cleaned={**article,'article_html':'<p>appropriate '+('newword '*510)+'</p>'}
        issue=e.UnverifiedClaims({'blocks':[{'id':0,'verdict':'unsupported'}]},[{'id':0,'text':'old claim'}])
        with patch.object(e,'audit_article_evidence',side_effect=[issue,None]) as audit,patch.object(e,'gemini',return_value=(json.dumps(risky),{})),patch.object(e,'revise_if_verbatim',return_value=cleaned) as rewrite,patch('builtins.print'):
            result=e.revise_unsupported_and_audit(article,[],[],'context',[])
            self.assertEqual(result,cleaned); self.assertEqual(rewrite.call_args.args[0],risky)
            self.assertEqual(audit.call_args_list[-1].args[0],cleaned['article_html'])

    def test_short_expansion_still_requires_strict_html_validation(self):
        import json
        article={'title':'Test','seo_title':'Test','meta_description':'Description','slug':'test','primary_keyword':'test','article_html':'<p>'+('a '*400)+'</p>'}
        extra='<h2>More</h2><p>'+('b '*110)+'</p>'
        with patch.object(e,'gemini',return_value=(json.dumps({'article_html_extra':extra}),{})) as model:
            expanded=e.expand_short_article(article,'context'); e.validate_article(expanded,[])
            self.assertEqual(expanded['title'],article['title']);model.assert_called_once()
        with patch.object(e,'gemini',return_value=(json.dumps({'article_html_extra':'<script>'+('b '*110)+'</script>'}),{})):
            with self.assertRaises(e.Stop): e.validate_article(e.expand_short_article(article,'context'),[])
        with patch.object(e,'gemini') as model:
            self.assertEqual(e.expand_short_article(expanded,'context'),expanded);model.assert_not_called()

    def test_fixed_marketing_cliche_is_softened_without_skipping_other_checks(self):
        article={'article_html':'<p>Find the perfect match.</p>'}
        with patch.object(e,'gemini') as model:
            result=e.revise_if_verbatim(article,[],'context',[])
            self.assertEqual(result['article_html'],'<p>Find a suitable option.</p>')
            model.assert_not_called()
        risky={'article_html':'<p>These tiles are perfect for every project.</p>'}
        with patch.object(e,'gemini',side_effect=e.Stop('blocked')) as model:
            with self.assertRaises(e.Stop):e.revise_if_verbatim(risky,[],'context',[])
            model.assert_called_once()

    def test_evidence_revision_repairs_bad_markup_once_then_reaudits(self):
        json=__import__('json')
        article={'title':'Test','seo_title':'Test','meta_description':'Description','slug':'test-topic','primary_keyword':'test','article_html':'<p>'+('oldword '*510)+'</p>'}
        broken='<section>'+('newword '*510)+'</section>'
        corrected='<p>'+('newword '*510)+'</p>'
        issue=e.UnverifiedClaims({'blocks':[{'id':0,'verdict':'unsupported'}]},[{'id':0,'text':'old claim'}])
        with patch.object(e,'audit_article_evidence',side_effect=[issue,None]) as audit,patch.object(e,'gemini',side_effect=[(json.dumps({'article_html':broken}),{}),(json.dumps({'article_html':corrected}),{})]) as model,patch('builtins.print'):
            self.assertEqual(e.revise_unsupported_and_audit(article,[],[],'context',[])['article_html'],corrected)
            self.assertEqual(model.call_count,2);self.assertEqual(audit.call_count,2)
            self.assertIn('old claim',model.call_args.args[0])
        with patch.object(e,'audit_article_evidence',side_effect=[issue,None]),patch.object(e,'gemini',return_value=(json.dumps({'article_html':broken}),{})) as model,patch('builtins.print'):
            with self.assertRaises(e.Stop): e.revise_unsupported_and_audit(article,[],[],'context',[])
            self.assertEqual(model.call_count,2)

    def test_new_draft_is_held_and_no_approval_keyboard_is_sent(self):
        p=copy.deepcopy(POST); p['title']['raw']=e.HOLD+'Tile guidance'
        polished={'title':'Tile guidance','meta_description':'desc','slug':'tile-guidance'}
        with patch.object(e,'wp',return_value={'id':13}) as create, patch.object(e,'current_post',return_value=p), patch.object(e,'send') as notify, patch.object(e,'wait_for_review') as approval:
            e.create_quality_hold(polished,'<p>Article</p><!-- '+e.MARKER+' -->',7)
            self.assertTrue(create.call_args.args[1]['title'].startswith(e.HOLD))
            self.assertEqual(create.call_args.args[1]['status'],'draft')
            self.assertEqual(len(notify.call_args.args),1)
            approval.assert_not_called()
    def test_new_draft_must_retain_hold(self):
        polished={'title':'Tile guidance','meta_description':'desc','slug':'tile-guidance'}
        with patch.object(e,'wp',return_value={'id':13}),patch.object(e,'current_post',return_value=POST),patch.object(e,'send') as notify:
            with self.assertRaises(e.Stop): e.create_quality_hold(polished,'text',7)
            notify.assert_not_called()
    def test_quote_apostrophe_restoration_uses_actual_contiguous_source(self):
        source={'text':'Crossville’s unpolished tile features a natural matte surface.'}
        row={'blocks':[{'id':0,'verdict':'supported','evidence':[{'source_index':0,'quote':"Crossville's unpolished tile features a natural matte surface."}]}]}
        fixed=e.restore_quote_apostrophes(row,[source])
        self.assertEqual(fixed['blocks'][0]['evidence'][0]['quote'],source['text'])
        e.verify_evidence_audit([{'id':0}], [source],fixed)
        bad=copy.deepcopy(row);bad['blocks'][0]['evidence'][0]['quote']="Crossville's unpolished tile always features a matte surface."
        restored=e.restore_quote_apostrophes(bad,[source])
        with self.assertRaises(e.Stop):e.verify_evidence_audit([{'id':0}],[source],restored)

    def test_invalid_quote_gets_one_bounded_exact_repair(self):
        source={'text':'The source contains a complete and verifiable passage about the topic.'}
        bad={'blocks':[{'id':0,'verdict':'supported','evidence':[{'source_index':0,'quote':'This fabricated evidence is not in the source text.'}]}]}
        good={'blocks':[{'id':0,'verdict':'supported','evidence':[{'source_index':0,'quote':'a complete and verifiable passage about the topic.'}]}]}
        json=__import__('json')
        with patch.object(e,'gemini',side_effect=[(json.dumps(bad),{}),(json.dumps(good),{})]) as model,patch('builtins.print'):
            e.audit_article_evidence('<p>A claim.</p>',[source]); self.assertEqual(model.call_count,2)
        changed=copy.deepcopy(good); changed['blocks'][0]['verdict']='nonfactual';changed['blocks'][0]['evidence']=[]
        with patch.object(e,'gemini',side_effect=[(json.dumps(bad),{}),(json.dumps(changed),{})]) as model,patch('builtins.print'):
            with self.assertRaises(e.Stop): e.audit_article_evidence('<p>A claim.</p>',[source])
            self.assertEqual(model.call_count,2)
    def test_quote_repair_is_targeted_and_can_downgrade_only(self):
        json=__import__('json')
        source={'text':'The source contains a complete and verifiable passage about the topic.'}
        bad={'blocks':[{'id':0,'verdict':'supported','evidence':[{'source_index':0,'quote':source['text']}]},
                       {'id':1,'verdict':'supported','evidence':[{'source_index':0,'quote':'A fabricated quotation that does not exist in source.'}]}]}
        repaired={'blocks':[{'id':1,'verdict':'unsupported','evidence':[]}]}
        with patch.object(e,'gemini',side_effect=[(json.dumps(bad),{}),(json.dumps(repaired),{})]) as model,patch('builtins.print'):
            with self.assertRaises(e.UnverifiedClaims) as issue: e.audit_article_evidence('<p>First claim. Second claim.</p>',[source])
            self.assertEqual(issue.exception.audit['blocks'][0],bad['blocks'][0])
            self.assertEqual(issue.exception.audit['blocks'][1]['verdict'],'unsupported')
            self.assertEqual(model.call_count,2)
        altered={'blocks':[{'id':0,'verdict':'nonfactual','evidence':[]},{'id':1,'verdict':'supported','evidence':[{'source_index':0,'quote':source['text']}]}]}
        with patch.object(e,'gemini',side_effect=[(json.dumps(bad),{}),(json.dumps(altered),{})]),patch('builtins.print'):
            with self.assertRaises(e.Stop): e.audit_article_evidence('<p>First claim. Second claim.</p>',[source])

    def test_quote_repair_never_retries_unsupported_verdict(self):
        json=__import__('json')
        bad={'blocks':[{'id':0,'verdict':'supported','evidence':[{'source_index':0,'quote':'A fabricated evidence quotation that does not exist.'}]},{'id':1,'verdict':'unsupported','evidence':[]}]}
        with patch.object(e,'gemini',return_value=(json.dumps(bad),{})) as model,patch('builtins.print'):
            with self.assertRaises(e.Stop): e.audit_article_evidence('<p>Claim A.</p><p>Claim B.</p>',[{'text':'The source contains a sufficiently long exact quotation.'}])
            self.assertEqual(model.call_count,1)
    def test_audit_array_shape_preserves_all_rows_and_requires_complete_coverage(self):
        import json
        source={'text':'The source contains a complete and verifiable passage about the topic.'}
        rows=[{'id':0,'verdict':'supported','evidence':[{'source_index':0,'quote':source['text']}]},
              {'id':1,'verdict':'nonfactual','evidence':[]}]
        with patch.object(e,'gemini',return_value=(json.dumps(rows),{})),patch('builtins.print'):
            e.audit_article_evidence('<p>First claim. Second claim.</p>',[source])
        variants=[rows[:1],[rows[0],rows[0]],
                  [rows[0],{'id':1,'verdict':'unsupported','evidence':[]}],
                  [rows[0],{'id':1,'verdict':'supported','evidence':[{'source_index':0,'quote':'This is a quotation invented by the model.'}]}]]
        for result in variants:
            with self.subTest(result=result),patch.object(e,'gemini',return_value=(json.dumps(result),{})),patch('builtins.print'):
                with self.assertRaises(e.Stop):
                    e.audit_article_evidence('<p>First claim. Second claim.</p>',[source])
    def test_audit_array_in_code_fence_and_object_wrapper(self):
        import json
        rows=[{'id':0,'verdict':'nonfactual','evidence':[]}]
        self.assertEqual(e.evidence_audit_response('```json\n'+json.dumps(rows)+'\n```','audit'),{'blocks':rows})
        self.assertEqual(e.evidence_audit_response(json.dumps([{'blocks':rows}]),'audit'),{'blocks':rows})
        self.assertEqual(e.evidence_audit_response(json.dumps({'blocks':rows}),'audit'),{'blocks':rows})
    def test_evidence_failure_prevents_passing(self):
        article='<p>There is a technical claim.</p>'
        with patch.object(e,'gemini',return_value=('{"blocks":[{"id":0,"verdict":"unsupported","evidence":[]}]}',{})):
            with self.assertRaises(e.Stop): e.audit_article_evidence(article,[{'text':'A source.'}])
    def test_article_rejects_script_and_unapproved_links(self):
        base={'title':'t','seo_title':'s','meta_description':'m','slug':'slug','primary_keyword':'k','rationale':'r','article_html':'<p>'+('word '*510)+'</p>'}
        e.validate_article(base,[])
        optional_rationale=dict(base);optional_rationale.pop('rationale');e.validate_article(optional_rationale,[])
        for suffix in ('<script>alert(1)</script>','<a href="https://evil.test/">x</a>','<img src="https://external.test/image.webp">'):
            with self.assertRaises(e.Stop): e.validate_article({**base,'article_html':base['article_html']+suffix},[])

if __name__=='__main__': unittest.main()
