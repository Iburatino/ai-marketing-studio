# Ad intelligence v0.3

Discover Meta and Google advertiser IDs, collect one page for a confirmed advertiser, compare captures and analyze visible creative text. Use `work/` for results. The existing market evidence and creative brief workflows still run offline.

## Preview and import locally

```sh
python3 ads.py discover meta 'Example HVAC'
python3 ads.py capture meta 42 --country US --competitor 'Example HVAC'
python3 ads.py capture meta 42 --country US --competitor 'Example HVAC' \
  --from-json examples/synthetic-meta-response.json --observed-on 2026-12-30 \
  --output work/example-ads.json
python3 ads.py analyze work/example-ads.json
```

The first two commands preview the exact tool and request body without using the Graphed CLI. The import reads a synthetic fixture used to demonstrate the schema. For a real response, use its original observation date. The capture expects Meta `results` with `ad_archive_id` and optionally `snapshot`, or Google `ads` with `creativeId` and optionally `format` and visible copy fields. A malformed envelope fails instead of producing a blank sample. An empty library response is valid and limited to the request's scope.

## Query Graphed with approval

Use the official `@graphed-inc/cli` with an authorized login. Verify your account and, if applicable, the project before running the command. The adapter has been checked against the published 0.0.31 CLI contract. The CLI authenticates the API request; the studio uses no API key flags or credential files. The MCP and Node SDK are also available from Graphed for other integrations. This feature uses only the CLI.

Get approval for the account, public query or advertiser, platform and maximum estimated credits. The example values below are placeholders.

```sh
python3 ads.py discover meta 'PUBLIC COMPETITOR NAME' --account ACCOUNT_ID \
  --max-estimated-credits 1 --request-id lookup-001 --execute --output work/advertisers.json
python3 ads.py capture meta PAGE_ID --country US --competitor 'PUBLIC COMPETITOR NAME' \
  --account ACCOUNT_ID --max-estimated-credits 1 --request-id pull-001 \
  --execute --output work/competitor-ads-first.json
```

Use `--project PROJECT_SLUG` when approval targets a specific project. If omitted, the CLI's normal project resolution applies. Discovery returns candidates with their library URLs. Confirm the advertiser before pulling ads. Use `google` and the returned `AR…` advertiser ID for Google. The Google listing has no country filter in this workflow. Only Meta requires `--country`.

Each live command checks the catalog and starts up to one paid request. It rejects missing, variable or over-limit quotes. The local limit applies to the catalog estimate. The settled charge can exceed that amount. The result records the run ID, estimated credits and approved estimate limit. When billing is available, it also records the charge and flags charges above the approved estimate limit. A null billed value means the charge could not be confirmed. An existing output file blocks the run before retrieval. After a timeout, use the same `--request-id` with the original scope and query to reuse the provider's idempotency key. Use a new request ID and output path for a newly authorized sample.

## Monitor and review

```sh
python3 ads.py compare work/competitor-ads-first.json work/competitor-ads-next.json \
  --output work/competitor-ads-diff.json
python3 ads.py analyze work/competitor-ads-next.json --output work/competitor-creative-review.json
```

Compare the same platform, advertiser and country scope. Results show IDs newly observed, observed in both samples, or absent from the later sample. The one-page collection records whether the provider returned a cursor. Treat missing IDs as absent from that sample. Start a new capture for each approved check.

Analysis summarizes formats, visible CTAs and word matches in available copy. Missing copy remains explicit, particularly in Google listing results. Visual and audio review requires a separate manual pass. Verify the links and dates, and copy reviewed `evidence` entries into a V0.2 market dataset. Use those IDs in independently written hypotheses. Keep ad spend, performance and live status unverified. Review source rights before reusing any creative material.

## QA

Run `python3 -m unittest discover -s tests -v`. Regression tests cover the local workflow, Graphed command arguments and synthetic responses, unknown and over-limit pricing, idempotency, billing lookup failure, provider schema errors and non-overwriting output. Authenticated response formats, actual billing and recovery on a live account require a separately approved smoke test.
