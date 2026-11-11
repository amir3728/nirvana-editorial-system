"""HTTPS queue client for optional Telegram webhook receiver; no credentials in URLs."""
import json, re
from urllib.parse import urlparse
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError

class QueueError(Exception): pass
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs): return None

def queue_request(base,secret,path,payload=None):
    u=urlparse(base)
    if (u.scheme!='https' or not u.hostname or not re.fullmatch(r'[a-z0-9-]+\.[a-z0-9-]+\.workers\.dev',u.hostname) or u.username or u.password or u.port or u.path not in ('','/') or u.query or u.fragment):
        raise QueueError('Invalid webhook queue address')
    if not isinstance(secret,str) or len(secret)<20 or path not in ('/queue','/ack'): raise QueueError('Invalid queue configuration')
    body=json.dumps(payload).encode() if payload is not None else None
    headers={'Authorization':'Bearer '+secret,'Content-Type':'application/json'}
    request=Request(base.rstrip('/')+path,data=body,headers=headers,method='POST' if body is not None else 'GET')
    try:
        with build_opener(NoRedirect()).open(request,timeout=20) as response:
            raw=response.read(1024*1024+1)
            if len(raw)>1024*1024: raise QueueError('Queue response too large')
            value=json.loads(raw)
            if not isinstance(value,dict): raise QueueError('Invalid queue response')
            return value
    except QueueError: raise
    except Exception: raise QueueError('Webhook queue request failed') from None

def process_queue(base,secret,handle):
    response=queue_request(base,secret,'/queue')
    updates=response.get('updates')
    if not isinstance(updates,list) or len(updates)>100: raise QueueError('Invalid updates')
    for update in updates:
        if not isinstance(update,dict) or type(update.get('update_id')) is not int or update['update_id']<0:
            raise QueueError('Invalid update')
        handle(update)
        result=queue_request(base,secret,'/ack',{'update_id':update['update_id']})
        if result.get('ok') is not True: raise QueueError('Queue confirmation failed')
