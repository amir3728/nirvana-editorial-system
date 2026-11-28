"""One-time, version-bound caption edit on draft 310; never publish."""
import editorial as e

PID=310
EXPECTED='3591e13cfc9aabb8'
PAGE='https://commons.wikimedia.org/wiki/File:Pacific_blue_ceramic_cemented_clean_tile_pattern_floor_ground_texture.jpg'
OLD=('<figcaption><a href="'+PAGE+'">Pacific blue ceramic cemented clean tile pattern floor ground texture.jpg</a> '
     'by Sisters.seamless / Wikimedia Commons (<a href="https://creativecommons.org/publicdomain/zero/1.0/">CC0</a>; '
     'resized and converted to WebP).; illustrative only, not evidence of a slip-resistance rating.</figcaption>')
NEW='<figcaption>Photo: Sisters.seamless / <a href="'+PAGE+'">Wikimedia Commons</a></figcaption>'

def main():
    uid=e.wp('/users/me?context=edit')['id']
    post=e.current_post(PID)
    body=e.raw(post)
    if (not e.is_ours(post,uid) or post.get('status')!='draft' or e.fingerprint(post)!=EXPECTED
        or post.get('modified_gmt')!='2026-11-28T08:41:57' or body.count(OLD)!=1
        or not e.post_has_image(post) or e.SOURCE_NOTE not in body):
        raise e.Stop('Draft no longer matches inspected version; no edit or review sent')
    new=body.replace(OLD,NEW,1)
    current=e.current_post(PID)
    if e.fingerprint(current)!=EXPECTED or not e.is_ours(current,uid) or current.get('status')!='draft':
        raise e.Stop('Draft changed before update; no edit or review sent')
    e.wp('/posts/'+str(PID),{'content':new},'POST')
    saved=e.current_post(PID)
    restore={**saved,'content':{**saved['content'],'raw':body}}
    if (not e.is_ours(saved,uid) or saved.get('status')!='draft' or e.raw(saved)!=new
        or e.fingerprint(restore)!=EXPECTED or not e.post_has_image(saved)):
        raise e.Stop('Saved draft could not be verified; no review sent')
    print('Short caption saved and verified on draft',PID,flush=True)
    e.wait_for_review(saved,extra='توضیح زیر عکس کوتاه شد؛ لطفاً از دکمه‌های همین پیام برای بررسی استفاده کن.')
    print('New version sent for Telegram review; not published.',flush=True)

if __name__=='__main__': main()
