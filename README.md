# Nirvana Editorial System

Python/GitHub Actions pipeline for researching and drafting English tile-buyer articles for nirvanaport.com. WordPress stores drafts; a Telegram bot presents them for review and accepts an individual publish or reject decision. No article is published merely by generating or sending a draft.

## Operation

- `.github/workflows/editorial-pilot.yml` schedules draft-generation attempts daily at 06:17 UTC and polls decisions at :25 and :55 UTC. GitHub schedules can be delayed or missed. The `NIRVANA_AUTOMATION_ENABLED` and `NIRVANA_POLLING_ENABLED` repository variables gate scheduled runs.
- A WordPress webhook bridge can persist Telegram updates and request a workflow wake-up; polling is a fallback. `NIRVANA_USE_WP_BRIDGE` selects the bridge and `NIRVANA_CONTEXT_IMAGES_ENABLED` enables image selection.
- Configure credentials as Actions secrets, never source files. Generation intentionally selects explicit free Groq/OpenRouter variants, but provider plans, quotas and terms can change. See the workflow for actual secret names.
- Practical mode selects one or two relevant research sources and asks the editor to check facts against them and public Nirvana catalogue excerpts. It does not automatically append a references list; selected URLs are in the run log. Review the entire article, sources, links, image and rights before approving. AI checks are fallible. Rank Math fields are not set or fingerprinted; ordinary WordPress REST reads and publish writes are separate, so concurrent edits are not protected atomically. Do not edit a draft while its approval is being processed.
- Recent-post image checking applies to bot approvals only, not manual publication. An unavailable necessary image can hold a draft. Source discovery, model quotas and image screening may stop a run; success of a polling or test job does not prove draft generation succeeded.

## Main files

- `editorial.py`: research, model routing, article checks, WordPress drafts and Telegram decisions.
- `topic_plan.py`: ordered foundation topics and published-topic markers.
- `editorial_images.py`: Commons/Openverse discovery, licensing filters, visual review and image preparation.
- `safe_fetch.py`: destination-pinned HTTPS fetches for public research; see `FETCH_SECURITY_LAB.md` for historical context and limits.
- `wp-telegram-bridge/`: WordPress webhook and update queue. `nirvana-seo-readback.php` and `seo_bridge_prototype.py` are isolated experimental SEO prototypes, not connected to the live pipeline.
- `EDITORIAL_POLICY.md`: editorial rules and current operational limitations. `NIRVANA_PROJECT_HANDOFF.md`: dated history; older entries and its embedded file snapshots may be superseded by current code.

## Local tests

Install `requirements-images.txt` in an isolated environment, then run:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -q \
  test_editorial.py test_publication_gap.py test_practical_approval.py \
  test_fetch_security_gap.py test_pinned_fetch_prototype.py test_pinned_fetch_tls.py \
  test_bot_menu.py test_topic_plan.py test_wp_bridge_poll.py test_catalogue_images.py \
  test_telegram_edits.py test_edit_button.py test_editorial_images.py test_image_http_integration.py
php -l wp-telegram-bridge/nirvana-telegram-bridge.php
php test_wp_bridge.php
```

Tests use mocks or isolated loopback fixtures; passing them does not establish production content quality. A manual `dry-run` performs real research and AI calls but does not create a post or send Telegram messages. Check quotas and costs before running it.
