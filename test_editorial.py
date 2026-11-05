import copy, sys, unittest
from unittest.mock import patch
sys.path.insert(0, __import__('os').path.dirname(__file__))
import editorial as e

POST={'id':13,'author':7,'status':'draft','title':{'raw':'Tile guidance'},'content':{'raw':'<p>Useful.</p><!-- '+e.MARKER+' -->'},'slug':'tile-guidance','excerpt':{'raw':'A guide'},'featured_media':0,'categories':[],'tags':[]}

def callback(action, post=POST, sender=55, sig=None):
    return {'id':'callback','from':{'id':sender},'message':{'chat':{'id':55,'type':'private'}},'data':f'{action}:13:{sig or e.fingerprint(post)}'}

class Tests(unittest.TestCase):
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
    def test_rejection_stays_draft(self):
        with patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post',return_value=POST),patch.object(e,'wp') as write,patch.object(e,'send'),patch.object(e,'telegram'):
            e.callback(callback('r'),7)
            self.assertEqual(write.call_args.args[1]['status'],'draft')
            self.assertTrue(write.call_args.args[1]['title'].startswith(e.REJECTED))
    def test_approved_publish(self):
        published=copy.deepcopy(POST); published['status']='publish'; published['link']='https://nirvanaport.com/blog/example/'
        with patch.object(e,'chat_id',return_value=55),patch.object(e,'current_post',return_value=POST),patch.object(e,'wp',return_value=published) as write,patch.object(e,'api',return_value=(published,{})),patch.object(e,'fetch_public',return_value=(published['link'],'ok',{})),patch.object(e,'send'),patch.object(e,'telegram'):
            e.callback(callback('a'),7); self.assertEqual(write.call_args.args[1],{'status':'publish'})
    def test_article_rejects_script_and_unapproved_links(self):
        base={'title':'t','seo_title':'s','meta_description':'m','slug':'slug','primary_keyword':'k','rationale':'r','article_html':'<p>'+('word '*410)+'</p>'}
        e.validate_article(base,[])
        for suffix in ('<script>alert(1)</script>','<a href="https://evil.test/">x</a>'):
            with self.assertRaises(e.Stop): e.validate_article({**base,'article_html':base['article_html']+suffix},[])

if __name__=='__main__': unittest.main()
