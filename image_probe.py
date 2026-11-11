#!/usr/bin/env python3
"""Read-only check of catalogue-to-media lookup using the editorial account."""
import json
import editorial as e
_,body,_=e.fetch_public(e.SITE+'/wp-json/nirvana/v1/tiles?per_page=50&page=1')
tiles=json.loads(body)
image=e.catalogue_image({'article_html':'<p>Illustrative example.</p>'},tiles)
print('Usable WebP catalogue media:',json.dumps({k:image[k] for k in ('id','name','width','height')},ensure_ascii=False))
