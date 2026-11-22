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
    print('Diagnostic complete: no post, media, or message created.',flush=True)

if __name__ == '__main__': main()
