import os,json,base64,urllib.request,urllib.error
base='https://nirvanaport.com/wp-json/'
auth=base64.b64encode((os.environ['WORDPRESS_USERNAME']+':'+os.environ['WORDPRESS_APP_PASSWORD']).encode()).decode()
def get(path):
 try:
  req=urllib.request.Request(base+path,headers={'Authorization':'Basic '+auth,'User-Agent':'Nirvana-Site-Audit/1.0'})
  with urllib.request.urlopen(req,timeout=25) as r: return r.status,json.load(r)
 except urllib.error.HTTPError as e: return e.code,{}
 except Exception as e: return type(e).__name__,{}
status,me=get('wp/v2/users/me?context=edit'); caps=me.get('capabilities',{})
print('AUTH status',status,'permissions', {k:bool(caps.get(k)) for k in ('manage_options','edit_posts','edit_others_posts','install_plugins','activate_plugins','edit_theme_options')})
for pid in (305,282,257):
 status,p=get(f'wp/v2/posts/{pid}?context=edit'); meta=p.get('meta',{}); print('POST',pid,'status',status,'state',p.get('status'),'SEO fields in meta:',[k for k in meta if k.startswith('rank_math')], 'other rank fields:',[k for k in p if k.startswith('rank_math')])
status,plugins=get('wp/v2/plugins?per_page=100'); print('PLUGINS status',status)
if isinstance(plugins,list): print('SEO/cache plugins',[(p.get('plugin'),p.get('status')) for p in plugins if any(k in p.get('plugin','').lower() for k in ('rank-math','seo-by-rank','cache','litespeed'))])
for route in ('nirvana-editorial/v1/seo/305','wp/v2/settings?context=edit'):
 status,obj=get(route); print('ROUTE',route,'status',status, 'SEO setting keys:',[k for k in obj if 'rank' in k.lower() or 'sitemap' in k.lower()] if isinstance(obj,dict) else [])
print('Read-only audit: no post, setting, message or media was modified.')
for route in ('wp-abilities/v1/abilities/rank-math/get-post-seo-meta', 'wp-abilities/v1/abilities/rank-math/get-post-seo-meta/run?input%5Bpost_id%5D=305', 'wp-abilities/v1/abilities/rank-math/get-sitemap-status/run'):
 status,obj=get(route); print('ABILITY',route,'status',status)
 if isinstance(obj,dict):
  print('ABILITY data', {k:obj.get(k) for k in ('name','post_id','title','description','focus_keyword','seo_score','error','code','message','enabled') if k in obj})
print('Rank Math role:',bool(caps.get('rank_math_onpage_general')),'sitemap role:',bool(caps.get('rank_math_sitemap')))
