# Nirvana editorial rules

## Writing
- Use a natural, precise editorial voice rather than chatbot-style filler.
  Cut generic openers and conclusions, padded transitions and repetitive lists;
  vary rhythm naturally. Keep necessary caveats and do not invent experience,
  an expert reviewer, testimonials or facts to make the text sound human.
- See the style examples at https://styleguide.dynatrace.com/docs/best-practices/remove-ai-writing-patterns-from-content/
  and Google's people-first guidance at https://developers.google.com/search/docs/fundamentals/creating-helpful-content.
  These patterns are editorial clues, not proof of AI authorship. SEO results are
  not guaranteed, and a human must check the facts.
- Write in English with full technical depth when useful.
- Serve a beginner in the opening paragraph: explain practical usefulness and the
  relevant distinction, or the practical question the article answers.
- Give useful information in the first one or two sentences. Avoid generic
  introductions about the importance of procurement or selecting materials.
- Introduce and define the subject next, then gradually explain terminology,
  mechanisms, raw materials, tests and standards.
- Define unfamiliar terms at first use. Do not substitute unsupported
  simplifications for accurate technical distinctions.
- Apply this approach in drafting and both AI editorial passes, not only in
  articles about porcelain. AI review is not a factual guarantee.

## Conversion and on-page SEO
- Close each article with one brief, topic-specific invitation linked to a verified
  internal contact or relevant product page. Avoid unsupported promises or pushy copy.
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
- Current text route: Gemini, then optional OpenRouter `openrouter/free`.
- The same route applies to topic selection, source assessment, writing and review.
- Configure the optional key only as a GitHub Actions secret.
- One attempt per provider per stage, with a hard limit of 10 model requests per
  run. A provider that fails is skipped for the rest of that run.
- No automatic paid models or paid plugins. No long retry/sleep loops.
- Model context must remain complete valid JSON: if a size limit is exceeded,
  stop safely rather than silently slicing source evidence or allowed links.
- Backup diagnostics log bounded token counts and visible character counts only;
  missing or unsupported reasoning usage is not proof of its cause.
- A backup response must pass the same JSON, article, source and approval gates.
- For JSON requests, require providers supporting all requested parameters;
  an unavailable compatible free endpoint stops safely. Continue to validate JSON
  independently: parameter support is not a guarantee of a correct response.
- No backup may manufacture missing sources or substitute ungrounded content for
  a required grounded-search response.
- OpenRouter is optional. Its key and an isolated hosted fallback test were verified;
  this is not an end-to-end article-quality test. The free router does not guarantee
  a particular underlying model.

## Images
- No externally hotlinked images in published articles.
- Images are optional. Publish no image rather than an irrelevant, misleading,
  visibly flawed or unreviewed image.
- The current generation path saves image-free drafts: it does not force a
  catalogue rendering or require alt text when there is no image. It does not
  yet automatically discover, verify, or place external images.
- Prioritize a relevant explanatory image beside the section it helps explain;
  occasionally an appropriate decorative photo may be used. Do not insert
  images merely to satisfy a quota. For meaningful images, supply descriptive
  alt text; use empty alt text for purely decorative images.
- The following are requirements for a future image stage, not implemented
  image checks.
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
  650–1000 substantive words. Length is not proof of quality or factual support.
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
