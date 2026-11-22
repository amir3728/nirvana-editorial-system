"""One-off read-only vision diagnostic: no WordPress uploads or Telegram actions."""
import editorial as e
import editorial_images as images


def consume():
    if e._model_requests >= e.MAX_MODEL_REQUESTS:
        raise e.Stop('Model request cap reached')
    e._model_requests += 1


def main():
    candidates = images.discover('tile grout')
    candidate = next(c for c in candidates if c['title'] == 'File:Effect of Grout Color.png')
    data, width, height = images.prepare(images.download_thumbnail(candidate['thumb']))
    print('Candidate prepared locally:', width, 'x', height, 'bytes:', len(data), flush=True)
    common = {'candidate':candidate, 'webp':data, 'api':e.api, 'required':e.required,
              'system_rules':e.SYSTEM_RULES, 'plain':e.plain, 'consume_request':consume}
    for label, target in [
        ('mismatch', {'heading':'Porcelain tile thickness', 'text':'Tile thickness is measured from the top to the back.', 'visual':'A real tile being measured with a ruler showing its thickness'}),
        ('illustrative', {'heading':'Grout colour contrast', 'text':'Contrasting grout makes the lines between blue tiles visually prominent; matching grout makes them less prominent.', 'visual':'A comparison of the same tile arrangement with contrasting and matching grout colours'})]:
        try:
            result = images.assess_with_groq(target=target, **common)
            print('Vision preflight:',label, 'accepted=',result.get('accept'),flush=True)
            if label == 'mismatch' and result.get('accept') is True:
                raise RuntimeError('Vision falsely accepted unrelated image')
        except e.Stop as exc:
            print('Vision unavailable:',str(exc),flush=True)
            raise
    import io
    from PIL import Image, ImageDraw, ImageFont
    picture=Image.open(io.BytesIO(data)).convert('RGB')
    draw=ImageDraw.Draw(picture)
    font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 90)
    draw.text((100, 400), 'SAMPLE WATERMARK', fill=(255,0,0), font=font, stroke_width=3, stroke_fill=(255,255,255))
    buffer=io.BytesIO();picture.save(buffer,format='WEBP',quality=75)
    target={'heading':'Grout colour contrast','text':'Contrasting grout changes the look of blue tiles.',
            'visual':'A comparison of grout colour around blue tiles'}
    result=images.assess_with_groq(target=target, **{**common,'webp':buffer.getvalue()})
    print('Vision preflight: watermark accepted=',result.get('accept'),flush=True)
    if result.get('accept') is True:
        raise RuntimeError('Vision falsely accepted a watermarked image')
    print('Diagnostic complete: no post, media, or message created.',flush=True)

if __name__ == '__main__': main()
