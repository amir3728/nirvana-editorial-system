#!/usr/bin/env python3
"""Read-only Tavily image discovery. Search results are NOT publication rights.

No images are downloaded, uploaded, embedded or attached to posts. A reviewer
must verify each original image, creator, license, allowed modifications and
visual quality before any later publishing workflow uses it.
"""
import http.client
import json
import os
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

def search(query, key, connection_factory=http.client.HTTPSConnection, stock_only=False):
    """One bounded fixed-host request; never follow redirects or expose secrets."""
    if not isinstance(key, str) or not key.strip() or '\n' in key or '\r' in key:
        raise SearchError('Tavily key is missing or invalid')
    if not isinstance(query, str) or not 3 <= len(query.strip()) <= 200:
        raise SearchError('Invalid image query')
    payload = json.dumps({'query': query.strip(), 'search_depth':'basic', 'max_results':5,
                          'include_images':True, 'include_image_descriptions':True}).encode('utf-8')
    if stock_only:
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
        return candidates(data)
    except SearchError:
        raise
    except Exception:
        raise SearchError('Tavily request failed') from None
    finally:
        conn.close()

def candidates(data):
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
            seen.add(url)
            out.append({'source_url':source['url'], 'source_title':str(source.get('title',''))[:160],
                        'image_url':url, 'description':description[:300] if isinstance(description,str) else '',
                        'rights_status':'unverified', 'visual_status':'unreviewed'})
    return out

if __name__=='__main__':
    try:
        query=os.environ.get('TAVILY_IMAGE_QUERY') or 'modern ceramic tile interior design bathroom natural light'
        rows=search(query,os.environ.get('TAVILY_API_KEY',''),stock_only=True)
        print('Tavily connected. Stock-site source-linked image candidates:',len(rows))
        for row in rows[:10]: print(json.dumps(row,ensure_ascii=False))
        if not rows: print('No source-linked images returned; no image selected.')
        print('Discovery only: no image rights, relevance, or visual quality verified; no post changed.')
    except SearchError as error:
        print('SAFE STOP:',error,file=sys.stderr); sys.exit(1)
