# Experimental Rank Math readback bridge

**Local prototype only. Not installed on the live site and not connected to the production workflow. Do not enable automatic publication based on these tests.**

## Why
The existing application password can update Rank Math title and description, but the standard authenticated post REST response does not expose those fields. The current production approval fingerprint therefore does not cover them. `nirvana-seo-readback.php` is a candidate, read-only WordPress plugin; `seo_bridge_prototype.py` demonstrates validating the readback and including both exact stored fields in a separate fingerprint.

The candidate route accepts GET/HEAD only and requires an authenticated user who can edit the post, owns it, and whose post is a draft. It rejects other authors, pages, published posts, missing/empty/non-string metadata and inactive Rank Math. It sends private no-store cache headers. It does not create or update SEO metadata. The prototype requires an owned `[Needs verification]` draft before writing through Rank Math and verifies the returned values afterward. It is not wired to Telegram or live publication.

## Local experiment, 2026-11-08
An isolated localhost-only WordPress 7.1.4 installation with Rank Math 1.0.281, PHP 8.3.33 and MariaDB 10.11 passed tests with fictitious accounts and posts. The real site reported WordPress 7.1.4, Rank Math 1.0.281, PHP 8.3.36 and MySQL 8.0, so this lab is **not an identical copy** and is not proof of production compatibility.

- Actual Rank Math `updateMeta` and application-password authentication saved test metadata; the candidate read back exact stored values.
- Anonymous, wrong-user, another author's draft, published posts, pages, unauthorized write methods, missing/blank/non-string metadata and an inactive Rank Math were rejected. An author could read their own draft. Disabling the bridge removed its route; reactivation restored it.
- Prototype tests showed that changing SEO or article body changes its token; no actual publish or Telegram message occurred. Disabling the bridge failed closed.

## Important limits and next steps
- User reports a backup exists, but backup date, scope, restoration access and recovery have **not been verified**. There is no staging environment. Obtain a current recoverable backup and a rollback/recovery plan before considering live installation. A plugin change on a production site still has risk.
- These are separate HTTP requests. A comparison before publication is **not atomic**: a change can occur between the last read and publish. The prototype does not solve this race; do not claim that it locks every field or gives an atomic compare-and-publish. Analyze and test a server-side enforcement design before promising exact-version publication.
- Metadata values may contain Rank Math variables and rendered snippets can differ. The raw fields are not all SEO settings. The tests do not establish search ranking, canonical/indexing behavior or the rendered public snippet.
- Test WordPress capabilities, site-specific plugins, authentication, caches, failures, cleanup and rollback on a safe copy. Preserve the existing human-review hold. Do not send approval buttons for unreviewed content; do not simulate user consent.
- Until there is a tested deployment and migration plan, keep this candidate and prototype dormant, keep weekly generation disabled, and continue to disclose that production buttons do not cover Rank Math fields. Never place production credentials in this repository.
