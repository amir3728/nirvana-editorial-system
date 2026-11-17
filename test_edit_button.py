import copy,json,unittest
from unittest.mock import patch
import editorial as e
from test_editorial import POST

class EditButtonTests(unittest.TestCase):
 def setUp(self):
  self.p=copy.deepcopy(POST)
  self.p['content']['raw']='<p>Tile size affects layout.</p><h2>References</h2><ul><li>Source</li></ul><p>'+e.SOURCE_NOTE+'</p><!-- '+e.MARKER+' -->'
  self.sig=e.fingerprint(self.p)
 def cb(self,sender=55,sig=None):
  return {'id':'cb','from':{'id':sender},'message':{'chat':{'id':55,'type':'private'}},'data':f'e:13:{sig or self.sig}'}
 def reply(self,bot=True, sig=None, text='پاراگراف اول را ساده‌تر کن'):
  return {'text':text,'from':{'id':55},'chat':{'id':55,'type':'private'},'reply_to_message':{'from':{'is_bot':bot},'text':'✏️ درخواست اصلاح\nNE-EDIT:13:'+str(sig or self.sig)}}
 def test_review_has_edit_and_separate_approval(self):
  with patch.object(e,'send') as out:
   e.wait_for_review(self.p)
   buttons=[x['callback_data'] for row in out.call_args.args[1] for x in row]
   self.assertIn('e:13:'+self.sig,buttons);self.assertIn('p:13:'+self.sig,buttons)
 def test_button_prompts_without_writing_or_publishing(self):
  with patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post',return_value=self.p),patch.object(e,'telegram') as tg,patch.object(e,'wp') as write:
   e.callback(self.cb(),7);write.assert_not_called()
   self.assertEqual(tg.call_args.args[0],'sendMessage');args=tg.call_args.args[1]
   self.assertTrue(args['reply_markup']['force_reply']);self.assertIn('NE-EDIT:13:'+self.sig,args['text'])
 def test_stale_or_foreign_button_does_not_prompt(self):
  for p in [dict(self.p,author=8),dict(self.p,status='publish'),dict(self.p,content={'raw':self.p['content']['raw']+'changed'})]:
   with self.subTest(p=p),patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post',return_value=p),patch.object(e,'telegram') as tg,patch.object(e,'wp') as write,patch.object(e,'send'):
    e.callback(self.cb(),7);write.assert_not_called();self.assertFalse(any(c.args[0]=='sendMessage' for c in tg.call_args_list))
 def test_forcereply_natural_edit_and_new_review(self):
  result=copy.deepcopy(self.p);result['content']['raw']=result['content']['raw'].replace('Tile size affects layout.','Tile size changes the layout.')
  with patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post',side_effect=[self.p,self.p,result]),patch.object(e,'gemini',return_value=(json.dumps({'old':'<p>Tile size affects layout.</p>','new':'<p>Tile size changes the layout.</p>'}),{})) as model,patch.object(e,'wp') as write,patch.object(e,'wait_for_review') as review:
   model.side_effect=lambda *args,**kwargs: (self.assertTrue(e._generation_free_only) or json.dumps({'old':'<p>Tile size affects layout.</p>','new':'<p>Tile size changes the layout.</p>'}),{})
   e.handle_bot_message(self.reply(),7);write.assert_called_once();review.assert_called_once()
   self.assertEqual(set(write.call_args.args[1]),{'content'});self.assertFalse(e._generation_free_only)
 def test_prompt_version_is_checked_and_nonbot_marker_rejected(self):
  with patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post',return_value=self.p),patch.object(e,'wp') as write,patch.object(e,'send'),patch.object(e,'gemini') as model:
   e.handle_bot_message(self.reply(sig='0'*16),7);write.assert_not_called();model.assert_not_called()
   e.handle_bot_message(self.reply(bot=False),7);write.assert_not_called();model.assert_not_called()
 def test_foreign_callback_ignored(self):
  with patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post') as read,patch.object(e,'telegram') as tg:
   e.callback(self.cb(sender=123),7);read.assert_not_called();tg.assert_not_called()
if __name__=='__main__':unittest.main()
