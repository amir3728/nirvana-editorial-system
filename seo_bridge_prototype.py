"""Local-only prototype. Not deployed and does not publish posts."""
import hashlib,json
import editorial as e

def checked_seo(post, read):
    if post.get('status') != 'draft' or type(post.get('id')) is not int:
        raise e.Stop('SEO readback requires a draft')
    seo=read(post['id'])
    if not isinstance(seo,dict) or seo.get('post_id')!=post['id'] or type(seo.get('post_id')) is not int:
        raise e.Stop('Invalid SEO readback')
    for key in ('title','description'):
        if not isinstance(seo.get(key),str) or not seo[key].strip():
            raise e.Stop('Missing SEO readback')
    return {'title':seo['title'],'description':seo['description']}

def checked_fingerprint(post, read):
    seo=checked_seo(post,read)
    data={'core_fingerprint':e.fingerprint(post),'rank_math_title':seo['title'],'rank_math_description':seo['description']}
    return hashlib.sha256(json.dumps(data,sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:16]

def save_held_seo(pid,uid,article,current_post,write,read):
    """Allow writes only to our own held draft, then independently read back.

    Separate API requests are not atomic; this prototype is not a publication lock.
    """
    p=current_post(pid)
    if not e.is_ours(p,uid) or p.get('status')!='draft' or not e.title(p).startswith(e.HOLD):
        raise e.Stop('Not an owned held draft')
    seo_title=article.get('seo_title'); description=article.get('meta_description')
    if any(not isinstance(x,str) or not x.strip() for x in (seo_title,description)):
        raise e.Stop('Missing SEO fields')
    write(pid,seo_title,description)
    p=current_post(pid)
    if not e.is_ours(p,uid) or p.get('status')!='draft' or not e.title(p).startswith(e.HOLD):
        raise e.Stop('Held draft changed during SEO update')
    if checked_seo(p,read)!={'title':seo_title,'description':description}:
        raise e.Stop('SEO readback mismatch')
    return p
