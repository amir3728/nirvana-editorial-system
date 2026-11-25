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
- Draft generation uses explicit free-model routes on Groq and OpenRouter, not
  Gemini. Other operations may use Gemini followed by OpenRouter. Provider
  billing plans can change; free model names alone do not guarantee zero charges.
- Store provider keys as GitHub Actions secrets, never in the repository.
- The adapter limits each run to 25 model-route requests and skips failed routes
  for the rest of that run. Groq can make bounded retries for rate limits and
  specific JSON failures.
- No paid models or paid plugins are intentionally selected by generation.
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
- Images must be relevant, suitable and appropriately licensed; do not use
  an irrelevant, misleading, visibly flawed or unreviewed image as filler.
- The enabled image path searches Wikimedia Commons directly and through the
  Openverse index, rechecks the individual Commons record, and uses bounded
  visual screening. It can also produce a narrowly scoped original L-shaped
  floor diagram. Accepted images are uploaded to WordPress, with alt text and
  attribution where required. Metadata and AI screening are fallible; review
  visual relevance and rights.
- If no image is found, practical-mode drafts can be sent for review with a
  warning, except that after two recent published posts without images, an
  imageless draft is held and bot approval rechecks the condition. Manual
  publication and concurrent external edits are outside that guarantee.

## Pilot quality gate
- A source-assessment model may misclassify secondary material as primary, and
  a verbatim quotation does not prove that it supports a claim. Both source
  identity and entailment need independent editorial checking.
- In practical mode the model selects one or two relevant accessible external sources
  and reviews statements against their excerpts and supplied Nirvana records, with a
  focused follow-up model check and at most one correction/recheck. A single
  relevant source is sufficient; zero relevant sources stops the run. Strict mode also
  screens candidate primary-source identity. Source selection and long-verbatim checks
  are automated filters, not proof of factual entailment or originality.
- In the configured practical mode, eligible drafts are sent directly for
  explicit human review; strict evidence-audit mode creates a verification hold.
  A draft requiring an image remains held until attachment and readback succeed.
  Old buttons cannot approve a changed or held version, subject to the
  non-atomic and Rank Math limitations below.
- Practical mode requires at least 220 whitespace-separated body words and
  targets 300–500 without padding; strict mode requires 500 and targets 550–700. Length is not
  proof of quality or factual support.
- Manual `dry-run` performs research and AI drafting without creating a post or
  sending Telegram messages. `dry-run-audit` exercises the stricter per-claim
  audit; an incomplete audit or mismatched quotation stops safely. Failed dry
  runs are not publication-ready evidence.
- Research interleaves search results and a small, topic-matched directory of
  technical sources. Practical mode uses the source-relevance model, without a separate
  primary identity pass; strict mode screens relevance and primary identity.
  In strict mode, a screen identifying unsupported claims can trigger an article
  revision followed by a fresh complete audit; it never changes the original
  audit verdict. Practical mode instead uses source selection and an AI editorial
  pass, without blanket bans on all numbers or product details; it does not audit
  every claim. Verified Nirvana product excerpts may inform the article. A source
  link is optional and only appropriate if it actually supports the adjacent claim;
  no automatic references list is added. Selected source URLs remain in run logs.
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
  the already validated title, SEO fields and slug; the resulting body is rechecked
  for markup, originality, risky wording and the selected mode's quality gates. A missing body
  stops safely. Human review must still check that metadata fits the final article.
- The approval fingerprint covers title, body, slug, excerpt, featured image,
  categories and tags, but Rank Math fields are not exposed in the authenticated
  WordPress post response and are not fingerprinted. Verify those separately;
  changing Rank Math fields alone will not invalidate an existing button.
- The current pilot does not set Rank Math fields automatically.

## Publication
- Keep explicit Telegram approval. The fingerprint catches changes in the fields
  it covers, but the read and publish are separate requests and Rank Math fields
  are excluded; exact-version publication is not guaranteed.
- Hold drafts with unresolved factual issues. Scheduled generation makes attempts,
  not a promise of successful drafts or publications.
