import copy, unittest
from unittest.mock import patch
import editorial as e
from test_editorial import POST, callback

class PracticalApprovalTests(unittest.TestCase):
    def setUp(self):
        self.post=copy.deepcopy(POST)
        self.post['content']['raw'] += '<p>'+e.SOURCE_NOTE+'</p>'
    def test_review_shows_new_distinct_button_and_limits(self):
        with patch.object(e,'send') as send:
            e.wait_for_review(self.post)
            text,kbd=send.call_args.args
            self.assertIn('هوش مصنوعی',text)
            self.assertEqual(kbd[0][0]['callback_data'],f"p:13:{e.fingerprint(self.post)}")
            self.assertIn('Rank Math',text)
    def test_missing_image_warning_persists_in_review(self):
        self.post['content']['raw'] += '\n<!-- NIRVANA_IMAGE_UNAVAILABLE -->'
        with patch.object(e,'send') as send:
            e.wait_for_review(self.post)
        self.assertIn('بدون تصویر',send.call_args.args[0])
        self.assertEqual(send.call_args.args[1][0][0]['callback_data'],
                         f"p:13:{e.fingerprint(self.post)}")
    def test_missing_image_report_persists_in_review(self):
        report={'searches':[{'provider':'Wikimedia Commons','query':'tile floor','eligible':2}],
                'checked':[{'page':'https://commons.wikimedia.org/wiki/File:Tile.jpg',
                            'result':'vision_rejected','reasons':['broadly_relevant']}]}
        with patch.dict(e.os.environ,{'NIRVANA_SIMPLE_QA':'true'}),patch.object(e,'create_review_draft') as review:
            e.finish_generated_draft({},self.post['content']['raw'],7,{'status':'needed_unavailable','report':report})
        self.post['content']['raw']=review.call_args.args[1]
        with patch.object(e,'send') as send: e.wait_for_review(self.post)
        message=send.call_args.args[0]
        self.assertIn('tile floor',message)
        self.assertIn('File:Tile.jpg',message)
        self.assertIn('broadly_relevant',message)

    def test_image_report_keeps_later_fallback_searches(self):
        import base64, json
        rows=[{'provider':'Wikimedia Commons','query':'query '+str(i),'eligible':0} for i in range(22)]
        encoded=base64.urlsafe_b64encode(json.dumps({'searches':rows,'checked':[]}).encode()).decode().rstrip('=')
        report=e.image_report_text('<!-- NIRVANA_IMAGE_REPORT:'+encoded+' -->')
        self.assertIn('query 21',report)

    def test_catalogue_prefers_relevance_then_less_recent_products(self):
        tiles=[{'title':'Adrian','url':'https://nirvanaport.com/tiles/adrian/'},
               {'title':'Arena','url':'https://nirvanaport.com/tiles/arena/'},
               {'title':'Other','url':'https://nirvanaport.com/tiles/other/'}]
        posts=[{'content':{'raw':'<a href="https://nirvanaport.com/tiles/adrian/">Adrian</a>'}}]
        selected=e.select_catalogue_products(tiles,'Tile buyer guide',posts,2)
        self.assertNotIn(tiles[0],selected)
        self.assertEqual(e.select_catalogue_products(tiles,'Adrian collection',posts,1),[tiles[0]])
    def test_image_availability_does_not_block_practical_review(self):
        for status in ('needed_unavailable','unknown'):
            with self.subTest(status=status),patch.dict(e.os.environ,{'NIRVANA_SIMPLE_QA':'true'}), \
                 patch.object(e,'create_review_draft') as review,patch.object(e,'create_quality_hold') as hold:
                e.finish_generated_draft({},'body',7,{'status':status})
                self.assertIn('NIRVANA_IMAGE_UNAVAILABLE',review.call_args.args[1])
                self.assertIsNone(review.call_args.args[3])
                hold.assert_not_called()
    def test_selected_and_unnecessary_images_do_not_get_missing_warning(self):
        for result in ({'status':'not_needed'}, {'status':'disabled'},
                       {'status':'selected','image':{'vetted':True}}):
            with self.subTest(result=result),patch.dict(e.os.environ,{'NIRVANA_SIMPLE_QA':'true'}), \
                 patch.object(e,'create_review_draft') as review:
                e.finish_generated_draft({},'body',7,result)
                self.assertEqual(review.call_args.args[1],'body')
                self.assertEqual(review.call_args.args[3],result.get('image'))
    def test_strict_evidence_hold_is_not_weakened(self):
        with patch.dict(e.os.environ,{'NIRVANA_SIMPLE_QA':'false'}), \
             patch.object(e,'create_review_draft') as review,patch.object(e,'create_quality_hold') as hold:
            e.finish_generated_draft({},'body',7,{'status':'needed_unavailable'})
            hold.assert_called_once_with({},'body',7)
            review.assert_not_called()
    def test_invalid_selection_does_not_create_draft(self):
        for result in ({'status':'garbage'},{'status':'selected'}):
            with self.subTest(result=result),patch.object(e,'create_review_draft') as review, \
                 patch.object(e,'create_quality_hold') as hold,self.assertRaises(e.Stop):
                e.finish_generated_draft({},'body',7,result)
            review.assert_not_called()
            hold.assert_not_called()
    def test_authorized_matching_approval_publishes_only_status(self):
        published={'status':'publish','link':'https://nirvanaport.com/article/'}
        self.post['content']['raw'] += '<img src="https://example.com/tile.webp">'
        with patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post',return_value=self.post),patch.object(e,'wp_list',return_value=[]),patch.object(e,'wp',return_value=published) as write,patch.object(e,'send') as send,patch.object(e,'telegram'):
            e.callback(callback('p',post=self.post),7)
            write.assert_called_once_with('/posts/13',{'status':'publish'},'POST')
            self.assertIn('منتشر شد',send.call_args.args[0])
    def test_changed_unauthorized_or_held_never_publish(self):
        for variant, sender in [('changed',55),('other',55),('held',55),('status',55),('owner',33),('note',55)]:
            p=copy.deepcopy(self.post)
            if variant=='changed': p['content']['raw']+=' edited'
            if variant=='other': p['author']=8
            if variant=='held': p['title']['raw']=e.HOLD+p['title']['raw']
            if variant=='status': p['status']='publish'
            if variant=='note': p['content']['raw']=p['content']['raw'].replace(e.SOURCE_NOTE,'')
            with self.subTest(variant=variant),patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post',return_value=p),patch.object(e,'wp') as write,patch.object(e,'send'),patch.object(e,'telegram'):
                e.callback(callback('p',post=self.post,sender=sender),7); write.assert_not_called()
    def test_ambiguous_write_never_retried(self):
        self.post['content']['raw'] += '<img src="https://example.com/tile.webp">'
        with patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post',return_value=self.post),patch.object(e,'wp_list',return_value=[]),patch.object(e,'wp',side_effect=e.Stop('timeout')) as write,patch.object(e,'send') as send,patch.object(e,'telegram'):
            e.callback(callback('p',post=self.post),7);self.assertEqual(write.call_count,1);self.assertIn('نامشخص',send.call_args.args[0])
    def test_rejection_keeps_draft(self):
        with patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post',return_value=self.post),patch.object(e,'wp',return_value={}) as write,patch.object(e,'send'),patch.object(e,'telegram'):
            e.callback(callback('x',post=self.post),7)
            self.assertEqual(write.call_args.args[1],{'title':e.REJECTED+'Tile guidance'})
    def test_legacy_buttons_remain_disabled(self):
        with patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post') as read,patch.object(e,'wp') as write,patch.object(e,'send'),patch.object(e,'telegram'):
            e.callback(callback('a',post=self.post),7);e.callback(callback('r',post=self.post),7)
            read.assert_not_called();write.assert_not_called()

    def test_imageless_post_cannot_be_published_even_with_approval(self):
        empty={'status':'publish','featured_media':0,'content':{'rendered':'<p>Text</p>'}}
        with patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post',return_value=self.post), \
             patch.object(e,'wp_list',return_value=[empty,empty]),patch.object(e,'wp') as write, \
             patch.object(e,'send') as send,patch.object(e,'telegram'):
            e.callback(callback('p',post=self.post),7)
            write.assert_not_called()
            self.assertIn('منتشر نشد',send.call_args.args[0])

    def test_imageless_post_can_publish_with_approval_when_not_third(self):
        for history in ([],[{'status':'publish','featured_media':0,'content':{'rendered':'<p>Text</p>'}}]):
            with self.subTest(history=history),patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post',return_value=self.post), \
                 patch.object(e,'wp_list',return_value=history),patch.object(e,'wp',return_value={'status':'publish'}) as write, \
                 patch.object(e,'send') as send,patch.object(e,'telegram'):
                e.callback(callback('p',post=self.post),7)
                write.assert_called_once_with('/posts/13',{'status':'publish'},'POST')
                self.assertIn('منتشر شد',send.call_args.args[0])

    def test_with_an_image_approval_can_proceed(self):
        empty={'status':'publish','featured_media':0,'content':{'rendered':'<p>Text</p>'}}
        self.post['content']['raw']+='<figure><img src="https://example.com/tile.webp" alt="tiles" /></figure>'
        with patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post',return_value=self.post), \
             patch.object(e,'wp_list',return_value=[empty,empty]), \
             patch.object(e,'wp',return_value={'status':'publish'}) as write,patch.object(e,'send'),patch.object(e,'telegram'):
            e.callback(callback('p',post=self.post),7)
            self.assertEqual(write.call_args.args[1],{'status':'publish'})

    def test_imageless_streak_uses_published_content_or_featured_media(self):
        empty={'status':'publish','featured_media':0,'content':{'rendered':'<p>Text</p>'}}
        inline={**empty,'content':{'rendered':'<img src="https://example.org/a.jpg">'}}
        featured={**empty,'featured_media':9}
        self.assertTrue(e.image_required_after_two([empty,empty]))
        self.assertFalse(e.image_required_after_two([empty,inline]))
        self.assertFalse(e.image_required_after_two([featured,empty]))
        self.assertFalse(e.image_required_after_two([empty]))
        with self.assertRaises(e.Stop): e.image_required_after_two([empty,{'status':'publish'}])
        self.assertFalse(e.post_has_image({**empty,'content':{'raw':'<!-- <img src="x"> -->'}}))

    def test_missing_required_image_holds_draft(self):
        with patch.dict(e.os.environ,{'NIRVANA_SIMPLE_QA':'true'}), \
             patch.object(e,'create_quality_hold') as hold,patch.object(e,'create_review_draft') as review:
            e.finish_generated_draft({},'body',7,{'status':'unknown'},required_image=True)
            hold.assert_called_once_with({},'body',7,reason='image')
            review.assert_not_called()

    def test_unknown_published_history_never_publishes_imageless_post(self):
        with patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post',return_value=self.post), \
             patch.object(e,'wp_list',side_effect=e.Stop('unavailable')),patch.object(e,'wp') as write, \
             patch.object(e,'send'),patch.object(e,'telegram'):
            e.callback(callback('p',post=self.post),7)
            write.assert_not_called()

class PracticalClaimGuardTests(unittest.TestCase):
    def test_blocks_fragile_standards_and_product_suitability(self):
        for body in ['<p>ANSI A137.1 specifies sizes.</p>','<p>Tolerance is ±3.00%.</p>', '<p>Use 3/16 inch grout.</p>', '<p><a href="https://nirvanaport.com/tiles/arena/">Arena</a> is lighter and suitable for walls.</p>']:
            with self.subTest(body=body),self.assertRaises(e.Stop): e.practical_claim_guard(body)
    def test_blocks_observed_unsupported_claims_and_unlinked_product(self):
        examples=['<p>Dimensions tell you the exact footprint.</p>',
                  '<p>The order is always width by height.</p>',
                  '<p>The first number is the width, the second the length.</p>',
                  '<p>Thicker tiles can be used for high-traffic floors, while thinner tiles can be suitable for walls.</p>',
                  '<p>Large format means any tile larger than a typical small tile.</p>',
                  '<p>These are designed for seamless walls.</p>',
                  '<p>Large tiles require a flatter substrate.</p>',
                  '<p>Check if you need a level substrate.</p>',
                  '<p>Check the recommended grout joint; some suggest 3 mm.</p>',
                  '<p>Format refers to the intended application.</p>',
                  '<p>Size tolerances help anticipate height differences.</p>',
                  '<p>Smaller formats are more forgiving.</p>',
                  '<p>Explore a 60 × 60 glossy floor tile.</p>',
                  '<p>Unlike rigid building materials, tiles come in sizes.</p>',
                  '<p>They differ from the exact sizes of rigid building blocks because tiles vary.</p>',
                  '<p>Unlike materials where dimensions are often fixed, tiles vary.</p>',
                  '<p>This does not mean that a flat substrate is required.</p>',
                  '<p>The edges are not mechanically cut to a precise finish.</p>',
                  '<p>A 60 × 120 cm format is often referred to as a large-format panel.</p>',
                  '<p>The nominal size is the target dimension used for ordering.</p>',
                  '<p>Tile format numbers, such as 60 × 60 cm, indicate the intended face area.</p>',
                  '<p>The primary difference between categories lies in edge precision.</p>',
                  '<p>The tiles are not individually cut to a precise dimension.</p>',
                  '<p>Calibrated tiles, with their slightly more varied edges, need wider joints.</p>',
                  '<p>Arena is a square tile with a moderate thickness.</p>']
        for body in examples:
            with self.subTest(body=body),self.assertRaises(e.Stop): e.practical_claim_guard(body,['Arena'])
        e.practical_claim_guard('<p>Explore <a href="https://nirvanaport.com/tiles/arena/">Arena</a>.</p>',['Arena'])

    def test_detects_unverified_description_in_preceding_paragraph(self):
        link='<p>Explore <a href="https://nirvanaport.com/tiles/arena/">Arena</a>.</p>'
        with self.assertRaises(e.Stop):
            e.practical_claim_guard('<p>For a visual reference of formats and finishes, explore the following product page.</p>'+link)
        with self.assertRaises(e.Stop):
            e.practical_claim_guard('<p>Below is a neutral invitation to explore a tile that illustrates a common format and finish.</p>'+link)
        e.practical_claim_guard('<p>Compare formats using the actual technical data.</p>'+link)

    def test_separates_example_dimensions_from_neutral_product_link(self):
        e.practical_claim_guard('<p>60 × 60 cm is a square format.</p><p>Explore <a href="https://nirvanaport.com/tiles/arena/">Arena</a>.</p>')
        with self.assertRaises(e.Stop):
            e.practical_claim_guard('<p>Explore <a href="https://nirvanaport.com/tiles/arena/">Arena</a> to see a 60 × 120 cm format.</p>')

class PracticalRepairTests(unittest.TestCase):
    def test_observed_grout_finish_and_performance_errors_are_blocked(self):
        examples = [
            'For glossy tiles, a slightly wider joint can reduce the visual impact of any color mismatch.',
            'For matte tiles, tighter joints are often acceptable because the finish already softens contrast.',
            'Neither finish alone determines slip resistance or durability; those attributes depend on the grout formulation and the tile’s porosity.',
        ]
        for sentence in examples:
            with self.subTest(sentence=sentence):
                with self.assertRaises(e.Stop):
                    e.practical_claim_guard('<p>'+sentence+'</p>')
        e.practical_claim_guard('<p>Finish alone does not determine slip resistance. Follow applicable manufacturer guidance for joint selection.</p>')

    def test_final_bad_markup_can_be_repaired_without_changing_text(self):
        import json
        words='word '*310
        base={'title':'t','seo_title':'s','meta_description':'m','slug':'s',
              'primary_keyword':'s','article_html':'<p>ANSI A137.1 '+words+'</p>'}
        broken='<section><p>'+words+'<strong>ending</p></section>'
        fixed='<p>'+words+'<strong>ending</strong></p>'
        responses=[(json.dumps({'article_html':broken}),{}),
                   (json.dumps({'article_html':broken}),{}),
                   (json.dumps({'article_html':fixed}),{})]
        with patch.dict(e.os.environ,{'NIRVANA_SIMPLE_QA':'true'}), \
             patch.object(e,'gemini',side_effect=responses) as model:
            result=e.repair_practical_claims(base,[],'{}',[])
        self.assertEqual(result['article_html'],fixed)
        self.assertEqual(model.call_count,3)

    def test_markup_repair_cannot_change_text_links_or_bypass_gates(self):
        import json
        words='word '*310
        link='https://nirvanaport.com/tiles/arena/'
        original='<section><p>'+words+'<a href="'+link+'">Arena</a></p></section>'
        base={'title':'t','seo_title':'s','meta_description':'m','slug':'s',
              'primary_keyword':'s','article_html':original}
        failure=e.Stop('Article markup/link check: unsupported tag')
        candidates=[
            '<p>'+words+'different <a href="'+link+'">Arena</a></p>',
            '<p>'+('word '*309)+'<a href="'+link+'">word</a> Arena</p>',
            '<p>'+words+'<a href="https://elsewhere.example/">Arena</a></p>',
            '<p>'+words+'<a href="'+link+'">Arena</a>',
        ]
        with patch.dict(e.os.environ,{'NIRVANA_SIMPLE_QA':'true'}):
            for fixed in candidates:
                with self.subTest(fixed=fixed[-100:]), \
                     patch.object(e,'gemini',return_value=(json.dumps({'article_html':fixed}),{})):
                    with self.assertRaises(e.Stop):
                        e.recover_markup(base,[link],failure)
            malicious={**base,'article_html':'<script>alert(1)</script>'+original}
            with patch.object(e,'gemini') as model:
                with self.assertRaises(e.Stop): e.recover_markup(malicious,[link],failure)
                model.assert_not_called()

    def test_format_repair_still_rejects_risky_content(self):
        import json
        words='word '*310
        base={'title':'t','seo_title':'s','meta_description':'m','slug':'s',
              'primary_keyword':'s','article_html':'<p>ANSI A137.1 '+words+'</p>'}
        bad='<section><p>ANSI A137.1 '+words+'</p></section>'
        fixed='<p>ANSI A137.1 '+words+'</p>'
        responses=[(json.dumps({'article_html':bad}),{}),
                   (json.dumps({'article_html':bad}),{}),
                   (json.dumps({'article_html':fixed}),{})]
        with patch.dict(e.os.environ,{'NIRVANA_SIMPLE_QA':'true'}), \
             patch.object(e,'gemini',side_effect=responses):
            with self.assertRaises(e.Stop):
                e.repair_practical_claims(base,[],'{}',[])

    def test_product_links_are_separated_from_general_explanations(self):
        self.assertIn('Place every link to a Nirvana product in its own brief paragraph', e.STYLE_RULES)
        safe = ('<p>Different wall applications require project-specific checks.</p>'
                '<p>Explore <a href="https://nirvanaport.com/tiles/arena/">Arena</a>.</p>')
        e.practical_claim_guard(safe)
        with self.assertRaises(e.Stop):
            e.practical_claim_guard('<p>For wall applications explore <a href="https://nirvanaport.com/tiles/arena/">Arena</a>.</p>')

    def test_product_names_from_context_catch_unlinked_claims(self):
        import json
        base={'title':'t','seo_title':'s','meta_description':'m','slug':'s','primary_keyword':'s',
              'article_html':'<p>Arena has a moderate thickness. '+('word '*310)+'</p>'}
        fixed={'article_html':'<p>'+('word '*310)+'</p>'}
        ctx=json.dumps({'verified_internal_products':[{'title':'Arena'}]})
        with patch.dict(e.os.environ,{'NIRVANA_SIMPLE_QA':'true'}),patch.object(e,'gemini',return_value=(json.dumps(fixed),{})) as model:
            self.assertEqual(e.repair_practical_claims(base,[],ctx,[])['article_html'],fixed['article_html'])
            model.assert_called_once()

    def test_product_link_risk_is_in_repair_feedback(self):
        import json
        link='https://nirvanaport.com/tiles/arena/'
        risky='<p>Explore <a href="'+link+'">Arena</a> in 60 cm format. Check the details.</p>'
        base={'title':'t','seo_title':'s','meta_description':'m','slug':'s','primary_keyword':'s',
              'article_html':risky+'<p>'+('word '*310)+'</p>'}
        fixed={'article_html':'<p>Explore <a href="'+link+'">Arena</a>.</p><p>'+('word '*310)+'</p>'}
        with patch.dict(e.os.environ,{'NIRVANA_SIMPLE_QA':'true'}),patch.object(e,'gemini',return_value=(json.dumps(fixed),{})) as model:
            e.repair_practical_claims(base,[],json.dumps({'verified_internal_products':[{'title':'Arena'}]}),[link])
            self.assertIn('Explore Arena in 60 cm format. Check the details.',model.call_args.args[0])

    def test_simple_product_claim_is_removed_without_model_but_all_gates_run(self):
        link='https://nirvanaport.com/tiles/arena/'
        risky='<p>Explore <a href="'+link+'">Arena</a> in 60 cm format.</p>'
        base={'title':'t','seo_title':'s','meta_description':'m','slug':'s','primary_keyword':'s',
              'article_html':risky+'<p>'+('word '*310)+'</p>'}
        with patch.dict(e.os.environ,{'NIRVANA_SIMPLE_QA':'true'}),patch.object(e,'gemini') as model:
            out=e.repair_practical_claims(base,[],'{}',[link])['article_html']
            self.assertIn('<p>Explore <a href="'+link+'">Arena</a>.</p>',out)
            self.assertNotIn('60 cm format',out)
            model.assert_not_called()
        multiple='<p>Explore <a href="'+link+'">Arena</a> in 60 cm format. More details here.</p>'
        self.assertEqual(e.neutralize_simple_product_paragraphs(multiple),multiple)

    def test_cleaned_article_cannot_bypass_other_validation(self):
        import json
        link='https://nirvanaport.com/tiles/arena/'
        risky='<p>Explore <a href="'+link+'">Arena</a> in 60 cm format.</p>'
        base={'title':'t','seo_title':'s','meta_description':'m','slug':'s','primary_keyword':'s',
              'article_html':risky}
        with patch.dict(e.os.environ,{'NIRVANA_SIMPLE_QA':'true'}), \
             patch.object(e,'gemini',return_value=(json.dumps({'article_html':risky}),{})) as model:
            with self.assertRaises(e.Stop): e.repair_practical_claims(base,[],'{}',[link])
            self.assertEqual(model.call_count,2)

    def test_one_revision_removes_sensitive_numerical_claims(self):
        import json
        base={'title':'Tile size','seo_title':'Tile size','meta_description':'Tile size guide','slug':'tile-size','primary_keyword':'tile size','article_html':'<p>ANSI A137.1 '+('word '*310)+'</p>'}
        fixed={'article_html':'<p>'+('word '*310)+'</p>'}
        with patch.dict(e.os.environ,{'NIRVANA_SIMPLE_QA':'true'}),patch.object(e,'gemini',return_value=(json.dumps(fixed),{})) as model:
            result=e.repair_practical_claims(base,[],'context',[])
            self.assertEqual(result['article_html'],fixed['article_html']);model.assert_called_once()
            self.assertIn('ANSI A137', model.call_args.args[0])
    def test_one_guarded_retry_after_failed_revision(self):
        import json
        base={'title':'t','seo_title':'s','meta_description':'m','slug':'s','primary_keyword':'s','article_html':'<p>ANSI A137.1 '+('word '*310)+'</p>'}
        fixed={'article_html':'<p>'+('word '*310)+'</p>'}
        with patch.dict(e.os.environ,{'NIRVANA_SIMPLE_QA':'true'}),patch.object(e,'gemini',side_effect=[(json.dumps({'article_html':base['article_html']}),{}),(json.dumps(fixed),{})]) as model:
            self.assertEqual(e.repair_practical_claims(base,[],'context',[])['article_html'],fixed['article_html'])
            self.assertEqual(model.call_count,2)
            self.assertIn('still failed',model.call_args.args[0])
    def test_invalid_markup_gets_one_retry_but_never_bypasses_validation(self):
        import json
        base={'title':'t','seo_title':'s','meta_description':'m','slug':'s','primary_keyword':'s','article_html':'<p>ANSI A137.1 '+('word '*310)+'</p>'}
        bad={'article_html':'<p>'+('word '*310)+'<strong>unclosed</p>'}
        fixed={'article_html':'<p>'+('word '*310)+'</p>'}
        with patch.dict(e.os.environ,{'NIRVANA_SIMPLE_QA':'true'}),patch.object(e,'gemini',side_effect=[(json.dumps(bad),{}),(json.dumps(fixed),{})]) as model:
            self.assertEqual(e.repair_practical_claims(base,[],'context',[])['article_html'],fixed['article_html'])
            self.assertEqual(model.call_count,2)
    def test_risky_wording_gets_retry_without_bypassing_checks(self):
        import json
        base={'title':'t','seo_title':'s','meta_description':'m','slug':'s','primary_keyword':'s','article_html':'<p>ANSI A137.1 '+('word '*310)+'</p>'}
        bad={'article_html':'<p>Perfect '+('word '*310)+'</p>'}
        fixed={'article_html':'<p>'+('word '*310)+'</p>'}
        with patch.dict(e.os.environ,{'NIRVANA_SIMPLE_QA':'true'}),patch.object(e,'gemini',side_effect=[(json.dumps(bad),{}),(json.dumps(fixed),{})]) as model:
            self.assertEqual(e.repair_practical_claims(base,[],'context',[])['article_html'],fixed['article_html'])
            self.assertEqual(model.call_count,2);self.assertIn('Never use perfect',model.call_args.args[0]);self.assertIn('The check reported:',model.call_args.args[0])

    def test_final_fallback_discards_risky_product_and_rechecks_all_gates(self):
        import json
        link='https://nirvanaport.com/tiles/arena/'
        risky='<p>Explore <a href="'+link+'">Arena</a> for wall applications. Check its size.</p>'
        base={'title':'t','seo_title':'s','meta_description':'m','slug':'s','primary_keyword':'s',
              'article_html':risky+'<p>'+('word '*310)+'</p>'}
        with patch.dict(e.os.environ,{'NIRVANA_SIMPLE_QA':'true'}),patch.object(e,'gemini',return_value=(json.dumps({'article_html':base['article_html']}),{})) as model:
            out=e.repair_practical_claims(base,[],'{}',[link])
            self.assertNotIn('wall applications',out['article_html'])
            self.assertNotIn(link,out['article_html'])
            self.assertEqual(model.call_count,2)
            e.practical_claim_guard(out['article_html'])
        too_short={**base,'article_html':risky+'<p>'+('word '*219)+'</p>'}
        with patch.dict(e.os.environ,{'NIRVANA_SIMPLE_QA':'true'}),patch.object(e,'gemini',return_value=(json.dumps({'article_html':too_short['article_html']}),{})):
            with self.assertRaises(e.Stop): e.repair_practical_claims(too_short,[],'{}',[link])

    def test_product_fallback_removes_cross_reference_to_neutral_link(self):
        preceding='<p>For a visual reference of formats and finishes, explore the following product page.</p>'
        link='<p>Explore <a href="https://nirvanaport.com/tiles/arena/">Arena</a>.</p>'
        cleaned=e.discard_risky_product_blocks(preceding+link)
        self.assertNotIn('visual reference',cleaned)
        self.assertIn('Arena',cleaned)
        e.practical_claim_guard(cleaned)

    def test_nearby_finish_description_cannot_label_linked_product(self):
        link='<p><a href="https://nirvanaport.com/tiles/arena/">Explore this tile</a></p>'
        for previous in ('<p>Explore a glossy-finish tile collection:</p>',
                         '<p>Explore a matte-finish tile collection:</p>'):
            with self.subTest(previous=previous):
                with self.assertRaises(e.Stop):
                    e.practical_claim_guard(previous+link)
                self.assertNotIn(previous,e.discard_risky_product_blocks(previous+link))

    def test_bad_revision_fails_closed(self):
        import json
        base={'title':'t','seo_title':'s','meta_description':'m','slug':'s','primary_keyword':'s','article_html':'<p>±5% '+('word '*310)+'</p>'}
        with patch.dict(e.os.environ,{'NIRVANA_SIMPLE_QA':'true'}),patch.object(e,'gemini',return_value=(json.dumps({'article_html':base['article_html']}),{})) as model:
            with self.assertRaises(e.Stop):e.repair_practical_claims(base,[],'context',[])
            self.assertEqual(model.call_count,2)

# Include Telegram edit safety tests in the existing explicit CI test list.
from test_telegram_edits import EditTests
