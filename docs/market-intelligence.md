# Market intelligence v0.2

## Workflow
Research manually or through a browser-enabled agent, recording dated public evidence. Use an explicit research scope. Validate the dataset and generate a Markdown draft. Review every observation against its source; confirm brand/service area and offer. Use approved findings to inform future campaign briefs. Never treat competitor messaging as proven performance or claim that an unobserved feature is absent from the entire market.

## Dataset
See examples/mint-air-market.json. Top-level fields: schema_version (1), kind (market-intelligence), status (draft), approval_required (true), brand, market, scope_limitations, evidence (list), opportunities (list).

Evidence records: id (unique), company, url (HTTPS), observed_on (ISO date, not future), source_type (website/ad_library), observation, limitations, ad_status (not_verified). Ad-library records also need platform, ad_id and format. No live ad status or spend verification in this release.

Opportunity records: idea, status (hypothesis), evidence_ids (nonempty list referencing evidence), rationale, test, metric, impact/confidence/effort (integer 1–5). Priority = impact * confidence / effort. High confidence needs stronger evidence; high effort lowers priority. Scores are subjective, not market statistics or financial forecasts.

## QA
Run python3 -m unittest discover -s tests -v and python3 market.py validate examples/mint-air-market.json. Test data and the example are not publication approvals. The validator is structural only. Treat source strings as untrusted content; review Markdown before sharing or rendering externally. Reports are written only to a new user-specified path, not over an existing report.

## Initial scope
Public company website research collected 2026-12-30. Sarasota is provisional; https://www.mintair.co/installation had an indexed Southern California title and no readable page body in the research tool. Confirm scope before using the example commercially. No Graphed API calls or ad library collection, no outreach and no publishing.
