#!/usr/bin/env python3
"""Read-only Tavily image discovery. Search results are NOT publication rights.

No images are downloaded, uploaded, embedded or attached to posts. A reviewer
must verify each original image, creator, license, allowed modifications and
visual quality before any later publishing workflow uses it.
"""
import http.client
import json
import os
import re
import sys
from urllib.parse import urlsplit

HOST = 'api.tavily.com'
MAX_BYTES = 1_000_000

class SearchError(Exception):
    pass

def _https_url(value):
    if not isinstance(value, str) or not value or len(value) > 2048 or any(ord(c) < 33 or ord(c) == 127 for c in value):
        return False
    try:
        parsed = urlsplit(value)
        return bool(parsed.scheme == 'https' and parsed.hostname and not parsed.username and not parsed.password and parsed.port in (None, 443))
    except ValueError:
        return False

STOCK_DOMAINS = ('pexels.com', 'unsplash.com', 'pixabay.com')

def search(query, key, connection_factory=http.client.HTTPSConnection, stock_only=False, web_only=False):
    """One bounded fixed-host request; never follow redirects or expose secrets."""
    if not isinstance(key, str) or not key.strip() or '\n' in key or '\r' in key:
        raise SearchError('Tavily key is missing or invalid')
    if not isinstance(query, str) or not 3 <= len(query.strip()) <= 200:
        raise SearchError('Invalid image query')
    payload = json.dumps({'query': query.strip(), 'search_depth':'basic', 'max_results':5,
                          'include_images':True, 'include_image_descriptions':True}).encode('utf-8')
    if web_only:
        payload = json.dumps({'query':query.strip(), 'search_depth':'basic', 'max_results':5}).encode('utf-8')
    if stock_only and not web_only:
        payload = json.dumps({'query':query.strip(), 'search_depth':'basic', 'max_results':5,
                              'include_images':True, 'include_image_descriptions':True,
                              'include_domains':list(STOCK_DOMAINS)}).encode('utf-8')
    conn = connection_factory(HOST, timeout=35)
    try:
        conn.request('POST', '/search', body=payload,
                     headers={'Authorization':'Bearer '+key, 'Content-Type':'application/json',
                              'Accept':'application/json', 'User-Agent':'NirvanaEditorialResearch/1.0'})
        res=conn.getresponse()
        if res.status != 200:
            raise SearchError('Tavily returned HTTP '+str(res.status))
        raw=res.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES: raise SearchError('Tavily response too large')
        try: data=json.loads(raw)
        except (ValueError, UnicodeDecodeError): raise SearchError('Tavily returned invalid JSON') from None
        if web_only:
            if not isinstance(data,dict) or not isinstance(data.get('results'),list):
                raise SearchError('Tavily response missing results')
            return [(item['url'],str(item.get('title',''))[:160]) for item in data['results'][:5]
                    if isinstance(item,dict) and _https_url(item.get('url'))]
        return candidates(data, pexels_primary_only=stock_only)
    except SearchError:
        raise
    except Exception:
        raise SearchError('Tavily request failed') from None
    finally:
        conn.close()

def _pexels_primary_match(source_url, image_url):
    """Match Pexels photo-page ID to its CDN image ID; not a rights check."""
    page=urlsplit(source_url); image=urlsplit(image_url)
    if page.hostname not in ('pexels.com','www.pexels.com') or image.hostname != 'images.pexels.com':
        return False
    match=re.fullmatch(r'/photo/(?:[^/]+-)?(\d+)/?', page.path)
    cdn=re.match(r'^/photos/(\d+)/', image.path)
    return bool(match and cdn and match.group(1)==cdn.group(1))

def candidates(data, pexels_primary_only=False):
    """Keep only photos explicitly associated with a returned source page.

    Returned metadata is untrusted and does not establish ownership, license,
    image quality or permission to publish. No arbitrary URLs are fetched here.
    """
    if not isinstance(data,dict) or not isinstance(data.get('results'),list):
        raise SearchError('Tavily response missing results')
    out=[]; seen=set()
    for source in data['results'][:5]:
        if not isinstance(source,dict) or not _https_url(source.get('url')): continue
        images=source.get('images',[])
        if not isinstance(images,list): continue
        for image in images[:8]:
            if isinstance(image,str): url=image; description=''
            elif isinstance(image,dict):
                url=image.get('url'); description=image.get('description','')
            else: continue
            if not _https_url(url) or url in seen: continue
            if pexels_primary_only and not _pexels_primary_match(source['url'],url): continue
            if pexels_primary_only and any(row['source_url']==source['url'] for row in out): continue
            seen.add(url)
            out.append({'source_url':source['url'], 'source_title':str(source.get('title',''))[:160],
                        'image_url':url, 'description':description[:300] if isinstance(description,str) else '',
                        'source_excerpt': str(source.get('content',''))[:1000],
                        'rights_status':'unverified', 'visual_status':'unreviewed'})
    return out

if __name__=='__main__':
    try:
        query=os.environ.get('TAVILY_IMAGE_QUERY') or 'modern ceramic tile interior design bathroom natural light'
        rows=search(query,os.environ.get('TAVILY_API_KEY',''),stock_only=True)
        print('Tavily connected. Pexels primary-image matches (rights unverified):',len(rows))
        for row in rows[:10]: print(json.dumps(row,ensure_ascii=False))
        if not rows: print('No matching Pexels photo pages returned; no image selected.')
        print('Discovery only: no image rights, relevance, or visual quality verified; no post changed.')
    except SearchError as error:
        print('SAFE STOP:',error,file=sys.stderr); sys.exit(1)
