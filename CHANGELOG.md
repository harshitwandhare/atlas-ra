# Changelog

## Unreleased
### Fixed
- **Repeated caption lines passed the procedure minimum.** Auto-captions say the same
  line several times, and ingest counted those repeats toward the three-step
  minimum. It now counts distinct steps, so a transcript that repeats one
  instruction no longer becomes a draft skill.

## 0.6.5 - 2026-12-21
### Fixed
- **Dead dashboard sockets stayed registered.** A half-closed connection raised
  something other than a disconnect and was never removed from the bus. Every
  client is unregistered when its handler exits.
- **The ingest endpoint ignored the store setting.** `ATLAS_SEMANTIC_DIR` now
  decides where ingested documents land.
- **Ingesting a source froze the server.** `POST /ingest` downloaded and parsed
  on the event loop, so the API, the dashboard socket and running goals stalled
  until it finished. It runs on a worker thread now, and a missing file answers
  404 instead of 500.
- **A running goal could be collected partway.** The orchestrator kept no
  reference to the task it started, and the event loop only holds a weak one.

## 0.6.4 - 2026-12-16
### Fixed
- **Destructive tools ran unchecked without an approval queue.** A registry
  given no queue executed them directly. It refuses them now.
- **Goals were routed on substrings.** "spreadsheet" and "threading" matched
  "read" and went to the research team. A hint has to start a word now.
- **The licence check could not fail.** It passes and fails on real licence
  data now.
- **Opening the dashboard during a run could strand the task.** A client that
  connected or dropped while an event was being sent raised inside the
  orchestrator, and the error handler published through the same bus, so the
  task could be left in `running`.

## 0.6.3 - 2026-12-05
### Fixed
- **A settled approval could be decided again.** A request that had been denied,
  or had timed out unanswered, could still be flipped to approved, so the queue
  reported an approval for an action that was refused. A second decision that
  arrived before the waiting tool resumed would even run it. The first decision
  is final now and the API answers 409 to any later one.
- **Dependency advisories.** Refreshed the frontend lockfile past the zod, qs,
  fast-uri, postcss-selector-parser, cross-spawn, terser and minimatch
  advisories published since 0.6.2.

## 0.6.2 - 2026-11-24
### Fixed
- **Ingesting a second video could store the first video's transcript.** Every
  download shared one working directory and the first `.srt` by name won, so a
  later URL, including one with no subtitles at all, could be saved to semantic
  memory with an earlier video's text. Each download now gets its own directory.
- **The ingest SSRF check let shared-address hosts through.** A host resolving to
  `100.64.0.0/10`, which includes Alibaba Cloud's metadata service at
  `100.100.100.200`, passed the check and reached yt-dlp, with or without an
  IPv4-mapped IPv6 wrapper. Only globally routable addresses are accepted now.
- **A quote in the email sender filter could change the IMAP search.** The
  filter went straight into the search string. It is escaped now, and the
  connection is logged out even when a fetch raises.
- **Dependency advisories.** Refreshed certifi, mcp, Next.js, sharp,
  brace-expansion and source-map-js past the advisories published since 0.6.1,
  and pinned the Vercel CLI used by the deploy workflow.

## 0.6.1 — 2026-09-12
### Fixed
- **The ingest pipeline let a caller point the server at its own internal
  network.** The `/ingest` endpoint hands whatever URL it's given straight to
  yt-dlp; a request for `http://127.0.0.1/...` or an internal `10.x` address
  would have the server fetch from itself. Added a DNS check that rejects
  hosts resolving to loopback, private, link-local, reserved, or multicast
  ranges before the subprocess call happens.
- **A URL starting with a dash could be parsed as a yt-dlp flag instead of the
  video URL.** Added a `--` separator before the URL so yt-dlp always treats
  it as positional, closing a command-line injection alert CodeQL flagged.
- **A malformed URL (`file://...` or one missing a host) still reached
  `subprocess.run`.** Only the higher-level `ingest()` call checked the
  scheme; `fetch_video_transcript` itself did not. Added the same check at
  the point where the subprocess call is built.
- **A transcript with a long run of unclosed `<` characters could hang the
  procedure extractor.** The SRT/HTML tag stripper backtracked quadratically
  on that input; bounded the tag body length so the worst case stays linear.
- **Sharp 0.35.3 had two high-severity libheif CVEs**, pulled in transitively
  through Next.js. Bumped the pinned override to 0.35.4.
- Cleaned up two CodeQL noise alerts in the test suite (a redundant import and
  a no-op lambda) that weren't actual bugs.

## 0.6.0 — 2026-08-15
### Changed
- React 18 → 19 and Next.js 15.5 → 16.3, landed as separate steps so each was
  verifiable on its own rather than as one bundled dependency PR.
- Next 16 removes `next lint`, so linting moved to the ESLint CLI:
  `.eslintrc.json` became `eslint.config.mjs` in flat-config form and the `lint`
  script is now `eslint .`. ESLint stays on 9.x and TypeScript on 5.x, because
  eslint-config-next bundles an eslint-plugin-react that calls the
  `context.getFilename()` ESLint 10 removed, and typescript-eslint refuses to
  load against TypeScript 7.
- Dependabot now holds back typescript 7, eslint 10 and tailwindcss 4. The web
  deps are updated as one group, so a single incompatible major was turning the
  whole batch red and blocking the safe bumps behind it.
### Fixed
- **Every brace-containing glob threw `TypeError: expand is not a function`.**
  The `brace-expansion` override pinned the whole tree to 5.0.9, which is
  ESM-only, but `minimatch@3` — still present under eslint core and the import,
  jsx-a11y and react plugins — needs the v1 CommonJS default export. Each
  vulnerable major is now pinned to its own patched release (1.1.18, 2.1.4), so
  the advisories stay closed and both API shapes resolve correctly.
- The hero event stream called `setCount` synchronously inside an effect body on
  every run of the reduced-motion branch, causing cascading renders. Reduced
  motion is now read through `useSyncExternalStore`, which is SSR-safe and also
  responds to preference changes live instead of only at mount.

## 0.5.0 — 2026-08-14
### Added
- Full CI/CD pipeline. Previously two jobs on floating action tags with no
  permissions block, no dependency scanning, and a single Python version. Now:
  lint + format, `mypy --strict`, tests on 3.10/3.11/3.12, evals, gitleaks over
  full history, `pip-audit`, licence check, `npm audit`, `tsc --noEmit`, and
  build — plus CodeQL and OpenSSF Scorecard weekly and a security heartbeat
  every third day. Actions are pinned by commit SHA; Dependabot watches them,
  the Python deps, and the npm deps.
- `scripts/capture_screens.py` and a README screenshot gallery.
- CONTRIBUTING now states how contributions are licensed (MIT, inbound equals
  outbound, with room to relicense future releases).
### Changed
- New visual identity: IBM Plex Sans / Space Grotesk / IBM Plex Mono via
  `next/font`, an indigo signal colour on cool blue-black, and a dot-matrix
  backdrop. Emerald is now reserved for the semantic done/approved state, so
  brand colour and success colour no longer mean the same thing.
- Next.js 14.2.35 → 15.5.23.
- README architecture diagram replaced with the task lifecycle; the component
  map stays in `docs/ARCHITECTURE.md`.
### Fixed
- **The site loaded no fonts at all.** `tailwind.config.ts` referenced
  `--font-sans` but nothing defined it and `body` never applied `font-sans`, so
  every page rendered in the browser's default serif.
- `cryptography` 49.0.0 carried PYSEC-2026-3552 → 50.0.0.
- Next.js 14.2.35 carried a high-severity Image Optimizer DoS advisory. The app
  uses no `next/image` and no async request APIs, so the migration surface was
  empty.
- `brace-expansion`, `fast-uri`, `glob`, `nanoid`, `js-yaml`, `postcss`, and
  `sharp` pinned or overridden out of their advisory ranges.
- Hero event stream sliced its step list, so the card grew as steps appeared and
  shoved the rest of the hero down the page. All steps now stay mounted and fade
  in, reserving full height from first paint.
- Preview notice claimed running `atlas serve` would switch the hosted page to
  real data. Browsers block an `https` origin from calling `http://localhost`,
  and the API allows only `http://localhost:3000` as a CORS origin, so it never
  could.
- The API reported version `0.1.0` while the package was `0.4.1`; it now reads
  the installed version.
- 15 backend files were unformatted.

## 0.4.1 — 2026-08-14
### Fixed
- Landing page claimed **4 execution tiers**. `executors/registry.py` documents
  four (1=API/code, 2=CLI, 3=browser, 4=screen), but `default_registry()` only
  registers tools at tiers 1 and 2 — tiers 3 and 4 are roadmap, as
  `docs/REQUIREMENTS_AUDIT.md` already stated. Now reads "2 execution tiers
  live".
- Hero stats used `flex-col-reverse`, which packs from the bottom, so the one
  label wrapping to two lines pushed its number out of line with the other
  three. Ordering within a normal column packs from the top instead.
- Dashboard: `/console` centred itself in `max-w-3xl` while the preview banner
  filled the whole `main`, so their left edges did not align. All dashboard
  screens now share one `max-w-6xl` container.
### Added
- `scripts/capture_screens.py` — reproducible README screenshots via headless
  chromium, with animations frozen so reruns are deterministic. Writes to
  `docs/screenshots/preview/`, kept separate from the real-run captures it
  cannot reproduce.
- README: landing-page hero plus a gallery of the site and dashboard.

## 0.4.0 — 2026-08-14
### Added
- Landing page at `/` — what ATLAS is, why it exists, the five-checkpoint task
  lifecycle, a layer diagram of the architecture, capabilities, and the
  engineering gates. Previously the root route was the goal-submission view, so
  anyone opening the deployed site landed on an unexplained text input.
- Hosted-preview mode: when the dashboard cannot reach a backend it serves
  sample tasks, skills, approvals, and events, and shows a notice explaining
  that the data is illustrative and that ATLAS runs locally. Detection is
  per-request, so a local run with `atlas serve` up shows real data with no
  configuration, and starting the server swaps the samples out without a
  reload.
### Changed
- Goal submission moved from `/` to `/console`; dashboard screens now live in an
  `(app)` route group behind the existing sidebar.
- Dashboard styling moved onto CSS custom properties wired into Tailwind
  (`bg`/`surface`/`raised`/`ink`/`muted`/`faint`/`line`/`brand`), replacing
  ad-hoc `zinc-*` classes.
### Fixed
- API: `GET /tasks/{task_id}` returned HTTP 200 with an `{"error": "not found"}`
  body for an unknown id, so callers had to inspect the payload to tell a miss
  from a hit. Now returns 404.
- API: `POST /approvals/{request_id}` indexed the request dict directly, so an
  unknown id raised a bare `KeyError` that surfaced as an unhandled 500. Now
  returns 404, with `ApprovalQueue.resolve()` raising an explicit `KeyError`.
- Landing page: hero stats paired an `sr-only` `<dt>` with a visible `<dd>`
  holding the same text, so screen readers announced every label twice.
- `backend/uv.lock` still pinned `atlas-ra` at 0.3.1 after the v0.3.2 release.

## 0.3.2 — 2026-07-30
### Added
- Ledger: `GET /tasks` accepts a `state` query param so the dashboard can filter
  the task table by status instead of always showing everything.

## 0.3.1 — 2026-07-23
### Fixed
- Semantic memory: `SemanticStore.search` skips blank or half-written lines in
  the append-only `docs.jsonl` instead of raising `JSONDecodeError`, so a write
  interrupted by a crash can no longer take down retrieval. Matches how the
  skill store already tolerates malformed files.
### Added
- Brand: geometric peak logo (light/dark) wired into the README and dashboard.
- Docs: SECURITY.md policy and an expanded CONTRIBUTING guide for the public
  open-source release.

## 0.3.0 — 2026-07-18
### Fixed
- Claude provider: SDK stream failures now yield a normalized ERROR event instead of
  raising out of the async generator (observed live: "Claude Code returned an error
  result" with SDK 0.2.121 / CLI 2.1.58)
- Orchestrator: task runs are supervised — any provider crash transitions the task to
  ESCALATED and emits ERROR through the event bus; previously the asyncio task died
  silently and the ledger row was stuck in RUNNING forever
- Ollama provider: blocking urllib call moved off the event loop (asyncio.to_thread);
  the API and dashboard no longer freeze for the duration of a local generation
### Added
- CLI: `atlas goal "…"` and `atlas tasks` (the docstring advertised goal; now it exists)
- Config: `ATLAS_OLLAMA_MODEL` / `ATLAS_OLLAMA_BASE_URL`
- Test suite 15 → 55: orchestrator lifecycle (success/retry/escalate/crash/skills),
  providers (registry, Ollama paths, Claude SDK failure + normalization), API endpoints
  incl. WebSocket, CLI (all commands, offline), memory tiers, and a full-stack e2e test
- ComfyUI workflows: Wan 2.2 5B i2v within 10 GB VRAM; LoRA training on native
  TrainLoraNode — with model/custom-node requirement docs
- TouchDesigner runbook against the local StreamDiffusion install + PowerShell launcher
- Docs: OPERATIONS.md, REQUIREMENTS_AUDIT.md (honest brief-vs-built), VERSIONS.md
- README: real dashboard screenshots from a fully local run (Ollama llama3.2:3b)

## 0.2.0 — 2026-07-17
### Added
- Tiered tool executors (run_python, run_powershell) with hard timeouts
- ApprovalQueue: destructive actions + outbound email are human-gated in code, not prompts
- Universal ingestion: PDF/PPTX/DOCX/TXT/SRT + video subtitles (yt-dlp); procedure
  extractor turns tutorials into draft skill playbooks
- Comms: email adapter protocol (IMAP reference), watcher with action-item extraction,
  send path that cannot bypass approval; Telegram notifier
- Providers: Ollama (local/offline) and LangGraph (vendor-neutral) alongside Claude
- Teams: Research and Ops definitions; keyword task router in the orchestrator
- Eval harness with scored regression cases, wired into CI (fails on regression)
- OpenTelemetry span per agent event (no-op without an exporter)
- Functional Approvals dashboard page; /approvals and /ingest API endpoints

## 0.1.0 — 2026-07-17
Initial scaffold: provider abstraction (Claude Agent SDK), task ledger, skills store,
orchestrator + Systems team + Critic loop, FastAPI + WebSocket bus, Next.js dashboard,
4 RA skill playbooks, CI, docs + ADRs.
