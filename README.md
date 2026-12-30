# AI Marketing Studio v0.5 — local control panel
Original independent implementation inspired by the public Graphed skill architecture; not a Graphed fork, integration or replacement for its hosted services.

## Start on Mac
Requires Python 3.9+; no pip packages. Unzip and open Terminal in this directory. Run:

```sh
python3 studio.py doctor
python3 -m unittest discover -s tests -v
python3 studio.py campaign --name mint-air-launch --goal 'Generate qualified consultation inquiries' --audience 'Homeowners planning premium comfort upgrades'
python3 studio.py video --name signature-demo --concept 'Luxury cinematic night-drive teaser' --duration 30 --format 9:16
python3 studio.py review work/mint-air-launch.json --name mint-air-launch-review
python3 studio.py handoff work/signature-demo.json --tool kling --name signature-demo-kling
python3 studio_web.py --open
```

Each command creates a local editable JSON brief in `work/`, refusing to overwrite an existing file. To review a brief: `python3 studio.py validate work/mint-air-launch.json`. This checks structure, not factual accuracy or creative quality. Example reports are drafts, not researched market findings. `campaign --brand NAME` and `video --style NAME` select any profile in `profiles/`; the defaults are `mint-air` and `night-drive`.

## Local control panel (v0.5)
`python3 studio_web.py --open` serves a step-by-step page at `http://127.0.0.1:8765/` (loopback only, no outbound requests, no pip packages). It walks through Start → Research → Campaign → Video → Handoff → QA review → Export with a drop zone, a field editor per brief kind, raw JSON, live validation, a shot timeline preview and the QA gate indicator. Dropped video or audio files are inventoried in the browser (name, size, duration) and never uploaded; dropped JSON opens as an unsaved draft. Saving writes to `work/` through the same validators as the CLI and asks before replacing an existing file. The page is a convenience over the CLI, not a deployment target; do not expose it beyond this machine.

## QA gate and handoff briefs (v0.4)
`studio.py review PATH --name NAME` creates a review record with the studio-quality-control checklist: structure, sources and dates, service claims, audience/CTA alignment, creative continuity, rights and privacy, accessibility, and cost/owner approval. Only the structure check is filled in automatically; every other check starts as `NOT CHECKED` and a reviewer records `PASS`, `FAIL` or `N/A` with a finding. The validator refuses `publication_ready: true` unless every check is `PASS` or `N/A` and `owner_approved` is true, so a draft cannot be labeled ready by accident. See [examples/mint-air-launch-review.json](examples/mint-air-launch-review.json).

`studio.py handoff PATH --tool kling|descript --name NAME` turns a valid video brief into a per-shot handoff brief: motion prompt, reference, continuity note and artifact watchlist for Kling; clip, in/out, transcript edits, captions and review notes for Descript. The record carries `executed: false` and unset cost/upload approvals; the CLI never calls either service, and a brief is not evidence that anything was generated. See [examples/signature-demo-kling-handoff.json](examples/signature-demo-kling-handoff.json).

For agent-driven work, open this directory in the ChatGPT desktop app/Codex or launch `codex` if already installed. Type `/skills` or invoke `$studio-market-intelligence`, `$studio-marketing-agent`, `$studio-video-director`, `$studio-seo`, or `$studio-quality-control`. These are project-local skills; they do not automatically install into mobile ChatGPT. Suggested first task: `Use $studio-market-intelligence to research three actual Mint Air competitors using public sources, then save a sourced gap analysis in work/. Do not spend credits.`

## Integration status
- ChatGPT/Codex: skill definitions provided, runtime discovery not tested here.
- Graphed ad intelligence: preview public Meta and Google ad-library requests, import local responses, compare competitor snapshots and analyze ad copy. A live request requires an authenticated Graphed CLI and explicit approval. See [V0.3 ad intelligence](docs/ad-intelligence.md).
- Kling AI and Descript: manual/agent handoff briefs only; no API calls in this package. Connector availability differs by host.
- Vercel: not deployed. Future dashboard should be a separate authenticated app.
- The core studio, market evidence tools and default ad workflows run locally. Live ad-library requests in `ads.py` are opt-in.

## Workflow
Research → source-backed insights → campaign brief → creative plan → user approves scope/cost → external production (optional) → QA → explicit publish approval. Keep the business brand profile separate from the cinematic preset; use either only when requested. `work/` is ignored by Git except its placeholder. Never commit credentials or private media. Update profiles only with explicit approval; keep a revision note.

## GitHub collaboration
See CONTRIBUTING.md. GitHub Actions runs the local doctor, unit tests and example validation on pushes and pull requests targeting main or develop. The workflow requires no service API credentials. GitHub-hosted runner usage may be subject to account limits. Configure branch rules requiring PRs and passing CI where supported by your plan. The package is intended for a private repository initially; review profiles and licensing before public distribution.

## Market intelligence (v0.2)
Use a browser-enabled agent to collect public evidence; the CLI deliberately makes no network requests. Copy the example JSON to create a new dataset. Record dated source observations separately from hypotheses, with explicit limitations. Use HTTPS source URLs. The validator checks structure and references, not truth, URL reachability or ad activity. Active ad claims are not supported in v0.2. All scores are subjective priorities (impact × confidence / effort), not measured ROI.

```sh
python3 market.py validate examples/mint-air-market.json
python3 market.py report examples/mint-air-market.json
python3 market.py report examples/mint-air-market.json --output work/mint-air-market.md
```

The initial Sarasota comparison is provisional. Verify Mint Air's service area and offer before using any campaign externally. No live ad scraping, paid Graphed calls or automatic publishing is implemented. The CLI refuses to overwrite reports. See `docs/market-intelligence.md` for the workflow and field definitions.
