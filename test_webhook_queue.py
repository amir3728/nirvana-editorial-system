import unittest
from unittest.mock import patch
import webhook_queue as q
class Tests(unittest.TestCase):
 def test_invalid_url_rejected_before_request(self):
  for url in ('http://a.b.workers.dev','https://a.b.workers.dev.evil.com','https://u:p@a.b.workers.dev','https://a.b.workers.dev/x','https://a.b.workers.dev:8443'):
   with self.subTest(url=url),self.assertRaises(q.QueueError):q.queue_request(url,'longsecret'*4,'/queue')
 def test_processes_before_ack(self):
  calls=[]
  def request(base,secret,path,payload=None):
   calls.append((path,payload));return {'updates':[{'update_id':8,'message':{}}]} if path=='/queue' else {'ok':True}
  with patch.object(q,'queue_request',side_effect=request):q.process_queue('x','x',lambda u:calls.append(('handle',u['update_id'])))
  self.assertEqual(calls,[('/queue',None),('handle',8),('/ack',{'update_id':8})])
 def test_failing_handler_never_acknowledges(self):
  with patch.object(q,'queue_request',return_value={'updates':[{'update_id':8}]} ) as r:
   with self.assertRaises(ValueError):q.process_queue('x','x',lambda u:(_ for _ in ()).throw(ValueError()))
   self.assertEqual(r.call_count,1)
 def test_invalid_update_never_processed(self):
  with patch.object(q,'queue_request',return_value={'updates':[{'update_id':True}]}) as r:
   with self.assertRaises(q.QueueError):q.process_queue('x','x',lambda u:self.fail())
   self.assertEqual(r.call_count,1)

class PollIntegrationTests(unittest.TestCase):
 def test_uses_queue_only_when_configured(self):
  import editorial as e
  import os
  update={'update_id':12,'message':{'text':'/status'}}
  with patch.dict(os.environ,{'NIRVANA_WEBHOOK_QUEUE_URL':'https://a.b.workers.dev','NIRVANA_WEBHOOK_POLL_SECRET':'secret'*5}),patch.object(e,'wp',return_value={'id':7}),patch.object(e,'handle_bot_message') as handle,patch.object(e,'telegram') as telegram,patch('webhook_queue.process_queue',side_effect=lambda url,secret,fn:fn(update)) as queue:
   e.poll();queue.assert_called_once();handle.assert_called_once_with(update['message'],7);telegram.assert_not_called()
