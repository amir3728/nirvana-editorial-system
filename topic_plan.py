"""A small first-party, ordered introduction plan for Nirvana's buyers.

Markers record topics created by this pipeline. A marker counts only on a
published post; unreviewed, rejected and deleted drafts are not completed work.
Coverage by old, differently worded articles still needs human review.
"""
import re

FOUNDATIONS = (
    {
        'id': 'tile-finishes-matte-glossy',
        'topic': 'Matte vs Glossy Tile Finishes: What Buyers Need to Know',
        'rationale': 'Explain finish terms used on Nirvana product pages and their practical differences.',
        'queries': ['matte glossy tile finish manufacturer technical guide', 'ceramic tile surface finish industry guidance'],
    },
    {
        'id': 'tile-size-format',
        'topic': 'Tile Size and Format: How to Read Tile Dimensions',
        'rationale': 'Explain the tile dimensions and formats displayed in the product catalogue.',
        'queries': ['tile size format dimensions manufacturer technical guide', 'ceramic tile dimensions industry specification guidance'],
    },
    {
        'id': 'tile-thickness',
        'topic': 'Tile Thickness Explained: What Buyers Should Check',
        'rationale': 'Explain the thickness information shown in the catalogue without assuming performance.',
        'queries': ['ceramic porcelain tile thickness manufacturer specification guide', 'ceramic tile thickness industry guidance'],
    },
    {
        'id': 'tile-area-carton-calculation',
        'topic': 'How to Calculate Tile Quantities: Area, Wastage and Cartons',
        'rationale': 'Explain area, wastage and whole-carton estimates used by the site calculator.',
        'queries': ['tile quantity calculation wastage boxes manufacturer guide', 'ceramic tile calculation quantity waste industry guidance'],
    },
    {
        'id': 'tile-packaging-pallets',
        'topic': 'Tile Packaging Explained: Cartons, Pallets and Shipping Weight',
        'rationale': 'Explain packaging and weight terminology used in the product catalogue.',
        'queries': ['tile packaging carton pallet weight manufacturer technical', 'ceramic tile packaging shipping pallet industry guidance'],
    },
)

MARKER_PREFIX = 'NIRVANA_TOPIC:'
VALID_ID = re.compile(r'^[a-z0-9]+(?:-[a-z0-9]+)*$')


def topic_marker(topic_id):
    if not isinstance(topic_id, str) or not VALID_ID.fullmatch(topic_id):
        raise ValueError('Invalid topic id')
    return '<!-- ' + MARKER_PREFIX + topic_id + ' -->'


def next_foundation(published_posts, include_drafts=False):
    """Return the next topic, or None if every planned topic is published.

    Posts must contain raw or rendered title/content, in the WordPress response
    shape. Exact historical titles are recognized; fuzzy title matches are not
    treated as proof of coverage. The regular duplicate gate still runs.
    """
    markers = set()
    titles = set()
    for post in published_posts:
        if post.get('status') != 'publish' and not (include_drafts and post.get('status') == 'draft'):
            continue
        content = post.get('content') or {}
        title = post.get('title') or {}
        body = content.get('raw', content.get('rendered', ''))
        text = title.get('raw', title.get('rendered', ''))
        if isinstance(body, str):
            markers.update(re.findall(r'<!--\s*NIRVANA_TOPIC:([a-z0-9]+(?:-[a-z0-9]+)*)\s*-->', body))
        if isinstance(text, str):
            titles.add(' '.join(text.casefold().split()))
    for item in FOUNDATIONS:
        if item['id'] not in markers and ' '.join(item['topic'].casefold().split()) not in titles:
            return dict(item)
    return None
