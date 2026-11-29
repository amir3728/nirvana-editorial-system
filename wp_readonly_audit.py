"""Isolated temporary-draft SEO contract test; never publishes or touches other posts."""
import os,json,base64,urllib.request,urllib.error,uuid
base='https://nirvanaport.com/wp-json/'
auth=base64.b64encode((os.environ['WORDPRESS_USERNAME']+':'+os.environ['WORDPRESS_APP_PASSWORD']).encode()).decode()
def req(path,payload=None,method=None):
 data=json.dumps(payload).encode() if payload is not None else None
 headers={'Authorization':'Basic '+auth,'User-Agent':'Nirvana-SEO-Contract/1.0','Content-Type':'application/json'}
 with urllib.request.urlopen(urllib.request.Request(base+path,data=data,headers=headers,method=method),timeout=30) as r:return json.load(r)
tag='NIRVANA_TEMP_SEO_TEST_'+uuid.uuid4().hex
pid=None
try:
 me=req('wp/v2/users/me?context=edit'); uid=me['id']
 post=req('wp/v2/posts',{'status':'draft','title':'[TEMP SEO TEST - DO NOT PUBLISH]','content':tag,'excerpt':'temporary diagnostic only'})
 pid=post['id'];print('Temporary draft:',pid,flush=True)
 post=req('wp/v2/posts/'+str(pid)+'?context=edit')
 if post['status']!='draft' or post['author']!=uid or post['content']['raw']!=tag: raise RuntimeError('Safety check failed')
 expected={'title':'Tile SEO Diagnostic 314159','description':'Temporary diagnostic description 271828. Never publish.','focus_keyword':'tile diagnostic keyword'}
 req('rankmath/v1/updateMeta',{'objectType':'post','objectID':pid,'meta':{'rank_math_title':expected['title'],'rank_math_description':expected['description'],'rank_math_focus_keyword':expected['focus_keyword']}})
 check=req('wp-abilities/v1/abilities/rank-math/get-post-seo-meta/run?input%5Bpost_id%5D='+str(pid))
 print('Readback:',json.dumps({k:check.get(k) for k in expected}),flush=True)
 if any(check.get(k)!=v for k,v in expected.items()): raise RuntimeError('SEO readback mismatch')
 print('PASS: title, description and focus keyword independently read back.',flush=True)
finally:
 if pid:
  try:
   p=req('wp/v2/posts/'+str(pid)+'?context=edit')
   if p.get('author')==uid and p.get('status')=='draft' and p.get('content',{}).get('raw')==tag:
    trashed=req('wp/v2/posts/'+str(pid),method='DELETE')
    print('Cleanup status:',trashed.get('status'),flush=True)
   else: print('Cleanup skipped: test draft changed; inspect',pid,flush=True)
  except Exception: print('Cleanup not confirmed; inspect draft',pid,flush=True)
