import copy,hashlib,unittest
from unittest.mock import patch
import editorial as e
import one_time_publish_sample as x
from topic_plan import topic_marker

class PublishSampleTests(unittest.TestCase):
    def test_changed_preview_stops_before_publication(self):
        p={'id':278,'author':7,'status':'draft','title':{'raw':e.HOLD+x.TOPIC},'content':{'raw':'changed <!-- '+e.MARKER+' --> '+topic_marker('tile-finishes-matte-glossy')}}
        with patch.object(x,'verify_sources'),patch.object(e,'wp_list',return_value=[]),patch.object(e,'wp',return_value={'id':7}) as wp,patch.object(e,'current_post',return_value=p),patch.object(e,'send') as send:
            with self.assertRaisesRegex(e.Stop,'changed'): x.run()
            wp.assert_called_once_with('/users/me?context=edit');send.assert_not_called()
    def test_rejects_wrong_status_owner_or_title(self):
        p={'id':278,'author':7,'status':'draft','title':{'raw':e.HOLD+x.TOPIC},'content':{'raw':'<!-- '+e.MARKER+' -->'}}
        for key,value in [('author',8),('status','publish'),('id',279)]:
            q=copy.deepcopy(p);q[key]=value
            with self.assertRaises(e.Stop):x.prepared_content(q,7)
    def test_publication_writes_only_specific_post_and_verifies(self):
        original={'id':278,'author':7,'status':'draft','title':{'raw':e.HOLD+x.TOPIC},'content':{'raw':'before <!-- '+e.MARKER+' -->'},'slug':'draft','excerpt':{'raw':'excerpt'}}
        final='after '+e.SOURCE_NOTE+' <!-- '+e.MARKER+' -->'
        saved=copy.deepcopy(original);saved['status']='publish';saved['title']['raw']=x.TOPIC;saved['content']['raw']=final;saved['link']=e.SITE+'/example/'
        with patch.object(x,'verify_sources'),patch.object(x,'prepared_content',return_value=final),patch.object(e,'wp_list',return_value=[]),patch.object(e,'wp',side_effect=[{'id':7},{}]) as wp,patch.object(e,'current_post',side_effect=[original,original,saved]),patch.object(e,'fetch_public',return_value=(saved['link'],'<p>'+e.SOURCE_NOTE+'</p>',{})),patch.object(e,'send') as send,patch('builtins.print'):
            x.run()
            self.assertEqual(wp.call_args.args,('/posts/278',{'title':x.TOPIC,'content':final,'status':'publish'},'POST'))
            send.assert_called_once()
    def test_change_during_preparation_prevents_write(self):
        original={'id':278,'author':7,'status':'draft','title':{'raw':e.HOLD+x.TOPIC},'content':{'raw':'before <!-- '+e.MARKER+' -->'},'slug':'draft','excerpt':{'raw':'excerpt'}}
        changed=copy.deepcopy(original);changed['slug']='changed'
        with patch.object(x,'verify_sources'),patch.object(x,'prepared_content',return_value='prepared'),patch.object(e,'wp_list',return_value=[]),patch.object(e,'wp',return_value={'id':7}) as wp,patch.object(e,'current_post',side_effect=[original,changed]),patch.object(e,'send') as send:
            with self.assertRaisesRegex(e.Stop,'changed during'):x.run()
            wp.assert_called_once();send.assert_not_called()
    def test_missing_sources_prevents_write(self):
        with patch.object(x,'verify_sources',side_effect=e.Stop('source missing')),patch.object(e,'wp',return_value={'id':7}) as wp,patch.object(e,'send') as send:
            with self.assertRaises(e.Stop):x.run()
            wp.assert_called_once();send.assert_not_called()
if __name__=='__main__':unittest.main()
