# Editorial topic order

The starter plan in `topic_plan.py` prioritizes five concepts visible in the product catalogue or calculator: finishes, dimensions, thickness, quantity calculations and packaging. It is an initial list, not proof that every important term on the site has been covered and not a keyword-volume ranking.

A topic is complete only when a published WordPress post retains its exact topic marker, or a published legacy post has exactly the planned title. Drafts, rejected items and AI output do not advance the plan. A pre-existing article with different wording is not automatically classified as coverage; the existing duplicate check may stop and require a manual decision. Keep topic markers when editing posts. The system checks the marker after saving a draft and stops if it was removed. If a published post loses its marker, the plan can revisit the topic and the duplicate guard may stop it.

Once the starter plan is complete, the existing model-based selection resumes, with a prompt to prioritize other unexplained site concepts and then practical buyer questions. Neither prompt nor lexical duplicate screening guarantees semantic completeness, search volume, rank or SEO results.

Drafts remain on verification hold. This change does not enable GitHub Actions, scheduling, automatic publication or Rank Math metadata; it does not alter the Telegram approval safeguards. Human factual and SEO review remains necessary.

Generation prefers the existing Groq key from the account verified on the Free plan on 2026-11-10, using `openai/gpt-oss-120b`, then `qwen/qwen3.8-27b` and the smaller `openai/gpt-oss-20b` as fallbacks, followed by the explicitly free `dots-studio/dots-3-note-preview:free` and `google/gemma-4-31b-it:free` OpenRouter variants as bounded fallback. It does not use Gemini. A future Groq plan upgrade changes billing; verify the plan before any upgrade. Free routing may be rate-limited, unavailable or produce incomplete results; errors stop without publishing.

Research is limited to a small reviewed publisher-domain allowlist and rejects redirects outside it. This is a publisher boundary, not proof of accuracy; a lack of suitable sources stops the run. Private draft bodies are not included in model context. Groq GPT-OSS requests low reasoning effort; Qwen requests no reasoning for drafting and low effort for evidence checks. OpenRouter requests reasoning disabled for drafting and low effort for evidence checks. The free models may become unavailable or fail to honor parameters; incomplete output still stops safely.

Evidence screening is performed in batches of at most 6 claim units; every unit and exact quotation remains subject to the same validation. The per-run model-call cap is 25, and runs still stop on missing or unverifiable results.
