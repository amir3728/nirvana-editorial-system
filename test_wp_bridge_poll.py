import unittest
from unittest.mock import patch
import editorial

class BridgePollTests(unittest.TestCase):
    def test_ack_after_process(self):
        calls=[]
        def bridge(path,payload=None,method=None):
            calls.append((path,payload)); return [{'update_id':4,'message':{'text':'/start'}}] if path=='/queue' else {'ok':True}
        with patch.object(editorial,'wp_bridge',bridge), patch.object(editorial,'handle_bot_message',side_effect=lambda msg,uid:calls.append(('process',uid))): editorial.poll_bridge(9)
        self.assertEqual(calls,[('/queue',None),('process',9),('/ack',{'update_id':4})])
    def test_no_ack_on_failure(self):
        with patch.object(editorial,'wp_bridge',return_value=[{'update_id':4,'message':{}}]) as bridge, patch.object(editorial,'handle_bot_message',side_effect=RuntimeError()):
            with self.assertRaises(RuntimeError): editorial.poll_bridge(9)
            self.assertEqual(bridge.call_count,1)
    def test_reject_bad_ids(self):
        with patch.object(editorial,'wp_bridge',return_value=[{'update_id':'bad'}]) as bridge:
            with self.assertRaises(editorial.Stop): editorial.poll_bridge(9)
            self.assertEqual(bridge.call_count,1)
if __name__=='__main__': unittest.main()

class DecisionClaimTests(unittest.TestCase):
    def test_cancelled_approval_never_publishes(self):
        update={'update_id':7,'callback_query':{'data':'p:11:0123456789abcdef'}}; calls=[]
        def bridge(path,payload=None,method=None):
            calls.append(path)
            return {'/queue':[update],'/claim':{'claimed':False},'/ack':{'ok':True}}[path]
        with patch.object(editorial,'wp_bridge',bridge),patch.object(editorial,'callback') as cb:
            editorial.poll_bridge(9); cb.assert_not_called()
        self.assertEqual(calls,['/queue','/claim','/ack'])
    def test_successful_claim_precedes_publication(self):
        update={'update_id':7,'callback_query':{'data':'p:11:0123456789abcdef'}}; calls=[]
        def bridge(path,payload=None,method=None):
            calls.append(path)
            return {'/queue':[update],'/claim':{'claimed':True},'/finish':{'ok':True},'/ack':{'ok':True}}[path]
        with patch.object(editorial,'wp_bridge',bridge),patch.object(editorial,'callback',side_effect=lambda *_: calls.append('process')):
            editorial.poll_bridge(9)
        self.assertEqual(calls,['/queue','/claim','process','/finish','/ack'])
