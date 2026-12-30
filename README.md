# AI Marketing Studio v0.2 — market intelligence preview
Original independent implementation inspired by the public Graphed skill architecture; not a Graphed fork, integration or replacement for its hosted services.

## Start on Mac
Requires Python 3.9+; no pip packages. Unzip and open Terminal in this directory. Run:

```sh
python3 studio.py doctor
python3 -m unittest discover -s tests -v
python3 studio.py campaign --name mint-air-launch --goal 'Generate qualified consultation inquiries' --audience 'Homeowners planning premium comfort upgrades'
python3 studio.py video --name signature-demo --concept 'Luxury cinematic night-drive teaser' --duration 30 --format 9:16
```

Each command creates a local editable JSON brief in `work/`, refusing to overwrite an existing file. To review a brief: `python3 studio.py validate work/mint-air-launch.json`. This checks structure, not factual accuracy or creative quality. Example reports are drafts, not researched market findings.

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
