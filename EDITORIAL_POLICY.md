# Nirvana editorial rules

## Writing
- Write in English with full technical depth when useful.
- Serve a beginner in the opening paragraph: explain practical usefulness and the
  relevant distinction, or the practical question the article answers.
- Give useful information in the first one or two sentences. Avoid generic
  introductions about the importance of procurement or selecting materials.
- Introduce and define the subject next, then gradually explain terminology,
  mechanisms, raw materials, tests and standards.
- Define unfamiliar terms at first use. Do not substitute unsupported
  simplifications for accurate technical distinctions.
- End each article after its references with: 'We strive to use reliable sources for
  our content.' This is not a substitute for checking factual claims.
- Do not infer slip resistance, wet-floor suitability, scratch resistance or cleaning
  frequency from a matte or glossy finish alone. Qualify product-specific descriptions
  rather than applying them to all tiles.
- Apply this approach in drafting and both AI editorial passes, not only in
  articles about porcelain. AI review is not a factual guarantee.

## Conversion and on-page SEO
- Where useful, make one or two natural, contextual references inside the article to
  verified, relevant Nirvana pages or products. Do not force links or invent product
  facts. Close with one brief, topic-specific invitation linked to a verified contact
  or relevant product page. Avoid unsupported promises or pushy copy.
- Use accurate, descriptive titles and meta descriptions, natural topic terminology,
  useful headings and contextual internal links. Do not optimize for a plugin score
  at the expense of usefulness, or invent search volumes, difficulty or ranking results.
- The automated pilot proposes SEO metadata but does not yet save Rank Math fields.
  A separate isolated diagnostic saved title and description through the Rank Math
  API on a temporary draft; the WordPress editor independently showed both fields.
  This does not establish programmatic readback or approval-fingerprint protection.
- Assess indexing, canonical tags, structured data and performance separately on
  the eventual public page; draft text alone cannot establish search performance.

## AI routing and runtime
- Generation uses Groq free-plan models first, then explicitly free OpenRouter
  variants; the Gemini key is not used by generation. A later Groq plan upgrade
  may change billing. See TOPIC_PLAN.md for exact models and constraints.
- Calls are bounded and the per-run cap is 25. Rate limits, unavailable providers,
  malformed responses, missing evidence and other errors stop the run safely.
- Model context must remain complete valid JSON. Source excerpts and site data are
  untrusted, and AI output must pass source, markup and other quality checks.
- Provider responses and AI checks do not establish factual correctness or rankings.

## Images
- No externally hotlinked images in published articles.
- Images are optional. Publish no image rather than an irrelevant, misleading,
  visibly flawed or unreviewed image.
- The current pilot does not generate or attach images; its HTML validator
  rejects image tags. The following are requirements for a future image stage,
  not implemented image checks.
- Prefer suitable company-owned images with confirmed usage rights.
- Generated images must be relevant and must not masquerade as real Nirvana
  products, factories or completed projects.
- Store an accepted image in the site's own WordPress media library.
- Proposed default for blog images: WebP, longest edge at most 1280 px, target
  80–150 KiB and a maximum of 150 KiB. Verify dimensions and actual bytes.
- Allow at most one generation attempt and two local compression attempts.
  If relevance, visual quality, rights or size cannot be confirmed, omit the image.
- Do not generate an image during Telegram polling. Generate at most once per
  article version and reuse it.
- Any future image-model stage requires its own tested free backup or a
  company-owned-image/no-image fallback, rather than unlimited retries.

## Pilot quality gate
- A source-assessment model may misclassify secondary material as primary, and
  a verbatim quotation does not prove that it supports a claim. Both source
  identity and entailment need independent editorial checking.
- The pilot screens candidate primary-source identity using exact source text and
  checks for long verbatim overlaps. These are automated filters, not proof of
  publisher authority, factual entailment, or originality; a human still checks.
- Before any approval buttons are sent, newly generated drafts are saved with
  `[Needs verification]` and held for human editorial review. Removing the hold
  and requesting a fresh review are deliberate steps; old buttons cannot approve
  a changed or held version.
- The body must have at least 500 whitespace-separated words; the writing target is
  550–700 substantive words. Length is not proof of quality or factual support.
- Manual `dry-run` performs research and AI drafting without creating a post or
  sending Telegram messages. An incomplete audit or mismatched quotation stops
  safely. Failed dry runs are not publication-ready evidence.
- Research interleaves search results and a small, topic-matched directory of
  technical sources; each still requires relevance and identity screening.
  A screen that identifies unsupported claims can trigger one article revision,
  followed by a fresh complete audit; it never changes the original audit verdict.
  A conservative wording screen flags absolute claims, selected unsupported capability
  language, and certain lot/caliber conflations in the body; SEO title and description
  are screened too. Evidence audit splits prose at sentence boundaries so separate
  claims receive separate verdicts; sentence splitting may be imperfect and a single
  sentence can still contain multiple claims. The parent block is supplied as context
  for pronouns, while each unit still needs its own verdict. It may over-flag and
  cannot detect every problem. Model screens
  and quotation matches cannot replace human source and claim review.
  Article titles are rechecked after each writing pass and the final revision for
  near-duplicates and lexical alignment with the chosen research topic. This is a
  conservative screen: synonyms can cause false stops, while overlap does not prove
  semantic alignment or novelty. Human editorial review remains essential.
  An originality or risky-wording rewrite changes the article body only and preserves
  the already validated title, SEO fields and slug; the resulting body is fully
  rechecked for markup, originality, risky wording and evidence. A missing body
  stops safely. Human review must still check that metadata fits the final article.
- The approval fingerprint covers title, body, slug, excerpt, featured image,
  categories and tags, but Rank Math fields are not exposed in the authenticated
  WordPress post response and are not fingerprinted. Verify those separately;
  changing Rank Math fields alone will not invalidate an existing button.
- The current pilot still does not set Rank Math fields automatically and does
  not add images. Do not turn on weekly generation until the full review,
  metadata, approval and publishing path is verified.

## Publication
- Keep the existing explicit Telegram approval gate for the exact article version.
- Hold drafts with unresolved factual issues. Do not enable scheduling before
  end-to-end verification and budget checks.
