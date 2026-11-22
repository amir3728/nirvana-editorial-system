"""Read-only model, search and vision experiment; no uploads or Telegram actions."""
import editorial as e

def main():
    article = ('<p>Grout colour can change how a tiled surface looks.</p>'
       '<h2>Matching and contrasting grout colours</h2>'
       '<p>Grout fills the joints between tiles. When grout is close in colour to the tile, '
       'the individual joints may appear less prominent; a contrasting grout colour makes '
       'the grid of joints more visually apparent. A side-by-side example helps readers '
       'see how the same tile layout appears with different grout colours.</p>'
       '<h2>Practical choices</h2><p>Choose the colour in light of the design and the '
       'actual tile. Compare samples before making a final decision, and check product '
       'instructions for the installation.</p>')
    e._generation_free_only=True
    result=e.choose_context_image(article)
    print('End-to-end contextual image status:',result['status'],flush=True)
    if result.get('image'):
        image=result['image']
        print('Selected section:',image['target']['heading'],flush=True)
        print('Selected source:',image['candidate']['page'],flush=True)
        print('Image dimensions:',image['width'],'x',image['height'],'bytes:',len(image['webp']),flush=True)
        print('Proposed alt:',image['alt'],flush=True)
    print('No post, media, or message created.',flush=True)

if __name__=='__main__': main()
