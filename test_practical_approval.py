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
    def test_authorized_matching_approval_publishes_only_status(self):
        published={'status':'publish','link':'https://nirvanaport.com/article/'}
        with patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post',return_value=self.post),patch.object(e,'wp',return_value=published) as write,patch.object(e,'send') as send,patch.object(e,'telegram'):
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
        with patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post',return_value=self.post),patch.object(e,'wp',side_effect=e.Stop('timeout')) as write,patch.object(e,'send') as send,patch.object(e,'telegram'):
            e.callback(callback('p',post=self.post),7);self.assertEqual(write.call_count,1);self.assertIn('نامشخص',send.call_args.args[0])
    def test_rejection_keeps_draft(self):
        with patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post',return_value=self.post),patch.object(e,'wp',return_value={}) as write,patch.object(e,'send'),patch.object(e,'telegram'):
            e.callback(callback('x',post=self.post),7)
            self.assertEqual(write.call_args.args[1],{'title':e.REJECTED+'Tile guidance'})
    def test_legacy_buttons_remain_disabled(self):
        with patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post') as read,patch.object(e,'wp') as write,patch.object(e,'send'),patch.object(e,'telegram'):
            e.callback(callback('a',post=self.post),7);e.callback(callback('r',post=self.post),7)
            read.assert_not_called();write.assert_not_called()

class PracticalClaimGuardTests(unittest.TestCase):
    def test_only_closes_clean_complete_final_paragraph(self):
        self.assertEqual(e.close_final_paragraph({'article_html':'<p>Complete sentence.'},[])['article_html'],'<p>Complete sentence.</p>')
        for body in ('<p>Incomplete sentence','<p><strong>Unclosed inline.','<p><script>Bad.</script>','<p><a href="https://evil.test/">Bad</a>.','<p>One.</p><p>Two.</p>'):
            self.assertEqual(e.close_final_paragraph({'article_html':body},[])['article_html'],body)
    def test_missing_slug_is_derived_from_reviewed_title_not_invalid_replaced(self):
        self.assertEqual(e.supply_missing_slug({'title':'Café Tile: Sizes & Formats'})['slug'],'cafe-tile-sizes-formats')
        self.assertEqual(e.supply_missing_slug({'title':'Tile','slug':'BAD slug'})['slug'],'BAD slug')
        self.assertEqual(e.supply_missing_slug({'title':'x '*200})['slug'],'x-'*49+'x')
        self.assertEqual(e.supply_missing_slug({'title':'Tile','slug':'existing-slug'})['slug'],'existing-slug')
    def test_blocks_fragile_standards_and_product_suitability(self):
        for body in ['<p>ANSI A137.1 specifies sizes.</p>','<p>Tolerance is ±3.00%.</p>', '<p>Use 3/16 inch grout.</p>', '<p><a href="https://nirvanaport.com/tiles/arena/">Arena</a> is lighter and suitable for walls.</p>']:
            with self.subTest(body=body),self.assertRaises(e.Stop): e.practical_claim_guard(body)
    def test_allows_example_dimensions_and_neutral_link(self):
        e.practical_claim_guard('<p>60 × 60 cm is a square format. Explore <a href="https://nirvanaport.com/tiles/arena/">Arena</a>.</p>')
    def test_blocks_percentages_written_as_words_or_digits(self):
        for phrase in ('ten percent','eight and ten percent','twenty-five per cent','10 percent','1.5 per cent','12%','ten-percent','5-percent'):
            with self.subTest(phrase=phrase),self.assertRaises(e.Stop):
                e.practical_claim_guard('<p>Allow '+phrase+' waste.</p>')
        e.practical_claim_guard('<p>Ask your installer which percentage is appropriate.</p>')
    def test_blocks_observed_unsupported_generalizations(self):
        for phrase in ('Smaller tiles generally produce less waste than large-format tiles.',
                       'Tiles are sold in whole cartons, not by the piece.'):
            with self.subTest(phrase=phrase),self.assertRaises(e.Stop):
                e.practical_claim_guard('<p>'+phrase+'</p>')
        e.practical_claim_guard('<p>Confirm the selling unit with your supplier.</p>')

class PracticalRepairTests(unittest.TestCase):
    def test_one_revision_removes_sensitive_numerical_claims(self):
        import json
        base={'title':'Tile size','seo_title':'Tile size','meta_description':'Tile size guide','slug':'tile-size','primary_keyword':'tile size','article_html':'<p>ANSI A137.1 '+('word '*310)+'</p>'}
        fixed={'article_html':'<p>'+('word '*310)+'</p>'}
        with patch.dict(e.os.environ,{'NIRVANA_SIMPLE_QA':'true'}),patch.object(e,'gemini',return_value=(json.dumps(fixed),{})) as model:
            result=e.repair_practical_claims(base,[],'context',[])
            self.assertEqual(result['article_html'],fixed['article_html']);model.assert_called_once()
    def test_bad_revision_fails_closed(self):
        import json
        base={'title':'t','seo_title':'s','meta_description':'m','slug':'s','primary_keyword':'s','article_html':'<p>±5% '+('word '*310)+'</p>'}
        with patch.dict(e.os.environ,{'NIRVANA_SIMPLE_QA':'true'}),patch.object(e,'gemini',return_value=(json.dumps({'article_html':base['article_html']}),{})):
            with self.assertRaises(e.Stop):e.repair_practical_claims(base,[],'context',[])

# Include Telegram edit safety tests in the existing explicit CI test list.
from test_telegram_edits import EditTests

from test_tavily_images import TavilyTests
