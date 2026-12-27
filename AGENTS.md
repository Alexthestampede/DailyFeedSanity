# AGENTS.md

Guidelines for agentic coding agents operating in this repository.

## Overview

DailyFeedSanity: processes RSS feeds concurrently, downloads webcomics, summarizes news articles with AI (one JSON call per article: title + summary + clickbait/ad verdicts), generates a daily HTML digest in `output/YYYY-MM-DD/index.html`. Version scheme `YYYYMMDD.N` in `src/config.py __version__` (bump `.N` for same-day releases).

## Commands

```bash
./dailyfeedsanity.sh                      # Run the app (uses .venv; sets cwd to project root)
python -m src.main                        # Run the app directly
python -m src.main --feeds <file> --all-entries   # Custom feeds, bypass 24h filter
./dailyfeedsanity.sh --config             # Interactive wizard (also: python -m src.utils.config_wizard)

python scripts/test_response_cleaner.py   # Unit tests: run standalone, NOT via pytest
python scripts/test_json_extractor.py     # (they have __main__ entry points)
python scripts/test_thinking_model_handling.py
python scripts/test_single_article_ornith.py   # Live end-to-end vs remote Ollama

python scripts/sync_modulle.py            # Sync vendored lib/modulle from ~/Aish/ModuLLe
python scripts/sync_modulle.py --check    # Drift report only

ruff check .                              # Lint
black .                                   # Format
```

**Test execution quirk:** many `scripts/test_*.py` are standalone scripts with `main()` functions (some take CLI args like `test_ollama_summarizer.py <url>`). Under pytest, parameter-less functions whose names look like tests but take args (e.g. `test_ollama_connection(server_url)`) get collected and ERROR at setup ("fixture not found"). Run these standalone: `python scripts/<name>.py`. Only `test_response_cleaner.py`, `test_json_extractor.py` (mock-only suites) are deterministic offline tests; the rest need a live Ollama server.

**Install:** `./setup.sh` (creates `.venv`, installs deps, runs wizard) or `pip install -r requirements.txt` + `python -m src.utils.config_wizard`.

## Configuration layering (critical)

Settings resolve: `.config.json` (wizard-written) → env vars → `src/config.py` defaults.

- User settings live in `.config.json` (NOT committed): `ai_provider`, `text_model`, `vision_model`, `ollama_base_url`, `enable_ad_detection`, `request_timeout`, `decision_model`, `decision_base_url`, `decision_ad_drop_threshold`, `text_think`, `text_num_ctx`, API keys.
- To change AI model/provider/timeout/ad-detection, update `.config.json` via wizard options [1]-[3], [14] toggle ad detection, [15] set request timeout, [16] set decision model (server-list picker + systemone probe), [17] model options (thinking / context window) - or edit the JSON directly.
- `request_timeout` (default 30s): HTTP fetches use it directly; **AI generation calls use 3x**. Raise to 300+ for large local models.
- `ENABLE_AD_DETECTION` in `src/config.py` is only the *default*; the per-instance setting from `.config.json` (`enable_ad_detection`) is what actually gates detection at runtime. Don't "fix" this by reading the constant at the call site.

## Architecture notes

- **Two AI layers:** `lib/modulle` (vendored generic abstraction, upstream: github.com/Alexthestampede/ModuLLe) provides `BaseAIClient`/`BaseTextProcessor`; `src/ai_client/` wraps it with domain logic (`DomainTextProcessor`: summarization, clickbait/ad detection). Keep application logic in `src/`, keep ModuLLe generic.
- **Two-stage processing (optional):** with `decision_model` set in `.config.json` (nimble/clef/d1k32/d1/d3 decision models on Ollama >= 0.35.1), the decision model **probes every article first** (~0.5s, title/excerpt state, `noul` probabilities, no generated text). Routing by `ad_probability`: `>= decision_ad_drop_threshold` (default 0.9, override in `.config.json`) drops the article pre-filter, **skipping the generative call entirely** (result kept, marked `prefiltered`, listed in a collapsed "Pre-filtered ads" section at the bottom of the digest with decider probabilities + model name for auditing); ambiguous band (`DECISION_AMBIGUOUS_LOW` 0.3 <= p < `DECISION_VERDICT_THRESHOLD` 0.7) goes full-JSON with generative verdicts; anything else runs two-stage (generative does summary+title only, verdicts from the reused probe - no second system_one request). Without `decision_model`, verdicts ride in the single JSON call. Each article is fetched exactly once (extract → probe → summarize all reuse the same text; the probe performs no HTTP requests).
- **Drop threshold (0.9 default, user preference - drop ads early):** borderline promo-sounding news can land in the low 0.9s (real case: a LEGO festival report scored ~0.91 and gets dropped at 0.9), so the collapsed pre-filtered audit section is the safety net - review it if real articles appear there and raise `decision_ad_drop_threshold` toward 0.97. Verdicts near the threshold are input-sensitive (0.48-0.77 on the same article with different excerpt lengths), so don't tune thresholds from a single probe.
- **`d1`, `d1k32`, `d1-16k` are the same model** - naming and forced-context (16k/32k) variants, verified numerically identical on the same input. Do not attribute behaviour differences to the name; differences come from input text, excerpt length, and the forced context window.
- **Strict model phasing (do not regress):** `system_one` may ONLY be called in the probe stage. Stage 3 callers pass `use_decision_model=False` to `generate_summary_single_call()`/`generate_summary()`, and probe verdicts are used without any model call. Ambiguous-band and probe-failed items get verdicts from the generative JSON - never a mid-stage decider call, which would load the decider while the LLM is resident and thrash both. Tests assert exactly one probe attempt per item and no decider calls in stage 3.
- **VRAM hygiene:** after stage 2, `unload_decision_model()` (via `OllamaClient.unload_model()`, `keep_alive: 0`) frees the decider's VRAM before the generative model loads, so a large LLM does not spill into system RAM. Verify with `curl -s <server>/api/ps` after a run: only the generative model should remain.
- **Decider offload:** `decision_base_url` (optional) points probes at a different Ollama server than the main provider; empty = same server (reuses the main client). A separate fast box for the decider makes Stage 2 ~1s for 60 articles (d1k32), while the big generative model stays where it is. Batching multiple articles into ONE systemone state was investigated and rejected: the API scores all questions against one shared state, so per-article attribution collapses (real ads scored 0.92 individually came back 0.15-0.37 batched; other layouts produced false positives at 0.99). One call per article is the supported pattern.
- **News flow (globally staged, batched):** across ALL feeds, not per feed: (1) extract + clean every entry (no AI), (2) decision-model probes for everything in concurrent batches of `DECISION_PROBE_BATCH_SIZE` (5) - one decider model-load window; measured ~1.9x speedup at 5 workers on the .150 server (OLLAMA_NUM_PARALLEL permitting), pure ads dropped here, (3) summarize all survivors, resolving feed languages lazily in this window so the generative model loads once. Extract failures produce visible failure results. Summarization text cap 10,000 chars; probe state cap 2,000.
- **Vendored copy diverges from upstream by import style only:** upstream uses absolute `from modulle.x import y` (assumes pip install); vendored uses package-relative (`from ...utils.x import`). After every sync, run `scripts/sync_modulle.py` which rewrites imports automatically. Hand-editing vendored files risks divergence - port changes upstream first, then sync.
- **Ollama call options (upstream, optional kwargs):** `generate()`/`chat()` accept `keep_alive`, `think`, `num_predict`, `num_ctx`, `top_p`, `top_k`, `repeat_last_n`; `OllamaClient.model_info()`/`context_length()` read `/api/show` (cached 5 min) and `modulle.utils.context_window` has `estimate_tokens()`/`fit_messages()`. The app currently wires `think` (`text_think`) and `num_ctx` (`text_num_ctx`) through `DomainTextProcessor(model_options=...)`, whose `_gen()` forwards them to every generative call and retries once without them if the call fails (unsupported model/flag degrades gracefully). Measured on Ornith: `think=False` -21% time, with `num_ctx=8192` -24%. Other kwargs are unused - use them rather than re-implementing.
- **Import-masking trap:** a stale `pip install -e` of ModuLLe 0.1.0 can satisfy `import modulle` in a dev shell and mask broken vendored imports. Verify with `sys.modules['modulle'] = None` before imports (sync script does this). The app's `.venv` has no such shadow.
- **Concurrency:** feed fetching is parallel (`ThreadPoolExecutor`, `MAX_CONCURRENT_FEEDS=10`); article work is globally staged (see news flow): probes are concurrent batches, summarization is sequential (one generative call per survivor). Generative summarization is the bottleneck.
- **Error visibility:** feed-level errors AND failed articles/comics all roll into the digest's Errors section and the end-of-run log. `success: False` results must not be silently dropped.

## Thinking models (hard-won)

Models like Qwen3/Qwen3.8/Nemotron/Ornith emit chain-of-thought either in `thought` tags or as plain text ("We need answer...", "The user wants me to..."). Handling lives in `lib/modulle/utils/response_cleaner.py` (tag stripping, reasoning detection, strict `parse_yes_no`) and `lib/modulle/utils/json_extractor.py` (extracts JSON from fenced/preamble/reasoning-wrapped responses). Provider clients and `DomainTextProcessor` both clean defensively. Never parse detection verdicts with `"yes" in response` - reasoning mentioning "yes" in passing flags everything.

**Ollama generation must go through `/api/chat`** (`OllamaTextProcessor.generate()` routes there): `/api/generate` truncates mid-response and leaks CoT with chat-template models. This was a production bug (logs/thehorror.html precedent).

## Live testing rules

- **Max 5 articles per live test run.** Use a trimmed feed file + `--all-entries`, or interrupt after 5. Never launch full `--all-entries` against a 59-entry feed as a "test".
- Live tests hit the user's remote Ollama (`http://192.168.2.150:11434` per `.config.json`) - a shared machine. Local `localhost:11434` may not have the same models.
- To get the current date: `date +%Y-%m-%d` (matches output-folder naming `YYYY-MM-DD`).

## Code style

- Python 3.8+: type hints on all params/returns, Google-style docstrings on public functions/classes
- `snake_case` functions/vars, `PascalCase` classes, `UPPER_CASE` constants, `_underscore` privates
- Imports: standard → third-party → local; explicit names (no `import *`)
- Logging: `from ..utils.logging_config import get_logger; logger = get_logger(__name__)` - never `print()` in `src/`
- Specific exception types, no bare `except:`; log-and-return-None is the established error style in AI-layer code
- Secrets only via env vars (`OPENAI_API_KEY`, `GEMINI_API_KEY`/`GOOGLE_API_KEY`, `ANTHROPIC_API_KEY`, `OLLAMA_API_KEY`); never commit keys or `.config.json`

## Version bump checklist

1. `__version__` in `src/config.py`
2. Run offline test suites (3 standalone scripts above)
3. If touching `lib/modulle`: run `python scripts/sync_modulle.py --check` first; port changes upstream, then sync
4. One small live run (≤5 articles) if AI-behavior code changed