# Architecture references
Reviewed 2026-12-30. No upstream code vendored or executed. These sources informed the workflow design; the starter is original and has no Graphed runtime dependency.
- https://github.com/graphed-inc/marketing-skills
- https://github.com/graphed-inc/marketing-skills/blob/main/skills/ad-spy/SKILL.md — ad library research and gap analysis; hosted vendor calls and deployment.
- https://github.com/graphed-inc/marketing-skills/blob/main/skills/ai-video-editor/SKILL.md — source labels, timeline edit documents, revision and approval before paid upload.
- https://github.com/graphed-inc/marketing-skills/blob/main/skills/ai-marketing-agent/SKILL.md — hosted Slack assistant, brand context and setup.
- https://developers.openai.com/codex/skills/ — project-local skills format.

## Ad intelligence references

Reviewed 2026-12-30. The Python adapter invokes an independently installed CLI. The studio includes no upstream implementation or dependencies.

- [Graphed CLI on npm](https://www.npmjs.com/package/%40graphed-inc%2fcli?activeTab=code) · Reviewed release 0.0.31 documentation and command definitions for catalog detail, `run`, `get`, billing metadata and idempotency. The package declares MIT.
- [Graphed ad-spy reference at 4c8ef77](https://github.com/graphed-inc/marketing-skills/blob/4c8ef777cfe381cdd2a7e959026408cec825ed5c/skills/ad-spy/app/packages/core/src/sources.ts) · Meta and Google names, request inputs and response fields. The reference repository declares [MIT](https://github.com/graphed-inc/marketing-skills/blob/4c8ef777cfe381cdd2a7e959026408cec825ed5c/LICENSE).
- [Graphed ScrapeCreators catalog](https://www.graphed.com/tools/providers/scrapecreators) · Public tools and indicative rates. The adapter checks the authenticated catalog before each paid call.
- [Graphed Terms](https://www.graphed.com/tos) and [privacy policy](https://www.graphed.com/privacy) · Hosted use and data handling have separate terms. Review the public-library and service terms before collecting or redistributing source material.
