import copy,json,unittest
from unittest.mock import patch
import editorial as e
from test_editorial import POST

class EditTests(unittest.TestCase):
 def setUp(self):
  self.p=copy.deepcopy(POST)
  self.p['content']['raw']='<p>Tile size affects layout.</p><h2>References</h2><ul><li>Source</li></ul><p>'+e.SOURCE_NOTE+'</p><!-- '+e.MARKER+' -->'
 def msg(self, text='این جمله را ساده‌تر کن', post=None):
  post=post or self.p
  return {'text':text,'from':{'id':55},'chat':{'id':55,'type':'private'},'reply_to_message':{'reply_markup':{'inline_keyboard':[[{'callback_data':f"p:13:{e.fingerprint(post)}"}]]}}}
 def test_targeted_edit_new_review_not_publish(self):
  result=copy.deepcopy(self.p);result['content']['raw']=result['content']['raw'].replace('Tile size affects layout.','Tile size changes the layout.')
  with patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post',side_effect=[self.p,self.p,result]),patch.object(e,'gemini',return_value=(json.dumps({'old':'<p>Tile size affects layout.</p>','new':'<p>Tile size changes the layout.</p>'}),{})),patch.object(e,'wp') as wp,patch.object(e,'wait_for_review') as review:
   e.handle_bot_message(self.msg(),7)
   wp.assert_called_once();self.assertEqual(wp.call_args.args[0],'/posts/13');self.assertEqual(set(wp.call_args.args[1]),{'content'})
   self.assertIn(e.SOURCE_NOTE,wp.call_args.args[1]['content']);review.assert_called_once()
 def test_stale_and_foreign_post_do_not_modify(self):
  for kind in ('stale','foreign','published'):
   modified=copy.deepcopy(self.p)
   if kind=='stale':modified['content']['raw']+='changed'
   if kind=='foreign':modified['author']=8
   if kind=='published':modified['status']='publish'
   with self.subTest(kind=kind),patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post',return_value=modified),patch.object(e,'gemini') as model,patch.object(e,'wp') as wp,patch.object(e,'send'):
    e.handle_bot_message(self.msg(),7);model.assert_not_called();wp.assert_not_called()
 def test_reject_untrusted_or_unsupported_new_html(self):
  for new in ('<p>Visit <a href="https://evil.example/">link</a></p>','<p><script>bad</script></p>','<p>ANSI A137.1</p>'):
   with self.subTest(new=new),patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post',return_value=self.p),patch.object(e,'gemini',return_value=(json.dumps({'old':'<p>Tile size affects layout.</p>','new':new}),{})),patch.object(e,'wp') as wp,patch.object(e,'send'):
    e.handle_bot_message(self.msg(),7);wp.assert_not_called()
 def test_never_edit_references_note_or_unrelated_fragment(self):
  for old in ('<li>Source</li>','<p>'+e.SOURCE_NOTE+'</p>','<p>invented</p>'):
   with self.subTest(old=old),patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post',return_value=self.p),patch.object(e,'gemini',return_value=(json.dumps({'old':old,'new':'<p>new</p>'}),{})),patch.object(e,'wp') as wp,patch.object(e,'send'):
    e.handle_bot_message(self.msg(),7);wp.assert_not_called()
 def test_foreign_sender_ignored(self):
  m=self.msg();m['from']['id']=999
  with patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post') as read,patch.object(e,'wp') as write:
   e.handle_bot_message(m,7);read.assert_not_called();write.assert_not_called()
 def test_concurrent_change_prevents_write(self):
  modified=copy.deepcopy(self.p);modified['content']['raw']+='changed'
  with patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post',side_effect=[self.p,modified]),patch.object(e,'gemini',return_value=(json.dumps({'old':'<p>Tile size affects layout.</p>','new':'<p>A clearer sentence.</p>'}),{})),patch.object(e,'wp') as wp,patch.object(e,'send'):
   e.handle_bot_message(self.msg(),7);wp.assert_not_called()
if __name__=='__main__':unittest.main()
