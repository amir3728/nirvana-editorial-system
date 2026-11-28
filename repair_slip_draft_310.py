"""One-off correction of previously diagnosed draft; never publish."""
import json
import editorial as e
import editorial_images as images

PID=310
TITLE='Slip‑Resistance Ratings (R‑Values) for Tile: How Buyers Should Evaluate Safety Performance'
PAGE='https://commons.wikimedia.org/wiki/File:Pacific_blue_ceramic_cemented_clean_tile_pattern_floor_ground_texture.jpg'

def consume():
    if e._model_requests >= e.MAX_MODEL_REQUESTS:
        raise e.Stop('Model request cap reached')
    e._model_requests+=1

def main():
    uid=e.wp('/users/me?context=edit')['id']
    post=e.current_post(PID)
    if (not e.is_ours(post,uid) or post.get('status')!='draft' or e.title(post)!=TITLE
        or post.get('modified_gmt')!='2026-11-26T17:04:31' or e.post_has_image(post)):
        raise e.Stop('Draft no longer matches inspected image-free draft; no changes made')
    original=e.raw(post)
    candidates=[c for c in images.discover('ceramic tile floor') if c.get('page')==PAGE]
    if len(candidates)!=1: raise e.Stop('Previously vetted photo not found with valid metadata')
    sections=images.sections(original,e.plain)
    if not sections: raise e.Stop('No verified insertion point')
    target=dict(sections[0],topic=TITLE,visual='A general ceramic tile floor illustration; no claim about its slip-resistance rating')
    blob,width,height=images.prepare(images.download_thumbnail(candidates[0]['thumb']))
    verdict=images.assess_with_groq(target,candidates[0],blob,api=e.api,required=e.required,
              system_rules=e.SYSTEM_RULES,plain=e.plain,consume_request=consume)
    alt=verdict.get('alt')
    if verdict.get('accept') is not True or not isinstance(alt,str) or not 12<=len(alt.strip())<=160 or any(c in alt for c in '<>\r\n'):
        raise e.Stop('Photo did not pass current visual review; no upload')
    image={'target':target,'candidate':candidates[0],'webp':blob,'width':width,'height':height,'alt':alt.strip()}
    saved=e.attach_context_image(post,original,uid,image,repair_missing=True)
    current=e.current_post(PID)
    if (e.fingerprint(current)!=e.fingerprint(saved) or not e.post_has_image(current)
        or 'NIRVANA_IMAGE_UNAVAILABLE' in e.raw(current) or 'NIRVANA_IMAGE_REPORT:' in e.raw(current)):
        raise e.Stop('Saved image draft could not be verified; no review sent')
    print('Verified image added to draft',PID,'source',PAGE,'webp_bytes',len(blob),flush=True)
    e.wait_for_review(current,extra='🖼 تصویر عمومی کاشی اضافه شد. این تصویر نشان‌دهنده رتبه مقاومت لغزش نیست؛ لطفاً متن و تصویر را بررسی کن.')
    print('New Telegram review sent; draft remains unpublished.',flush=True)

if __name__=='__main__': main()
