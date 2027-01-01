# Media Intelligence & Enhancement — v1.0
This pack extends AI Marketing Studio. Existing agent instructions remain authoritative. No dependency installation or provider credentials are included.

## Quick start
1. Open the workspace in VS Code Copilot Chat, attach media or supply its workspace path, and invoke `.github/prompts/media-enhance.prompt.md` (or paste its contents into an agent).
2. Select `auto-enhance`, `analyze-only`, or `capcut-plan`. Default is auto-enhance with local, non-destructive edits.
3. Inspect the generated output and QA report before publishing.

These Markdown files specify behavior; they do not themselves install an upload UI, run an editor, or grant provider access. Copilot support for prompt and instruction files varies by version. Any agent can read the files explicitly.

## Commands to try
- Analyze this video and enhance it using Midnight Signature.
- Analyze these images and enhance them for a premium marketing campaign.
- Create a timestamped CapCut edit plan for these Russian-language clips. Preserve the music.
- Implement the media pipeline described in IMPLEMENTATION.md; inspect the existing architecture first.

## Outputs
Use private, ignored job-local storage for analysis.md, creative-brief.md, edit-plan.json, capcut-plan.md, execution.json, qa.md, and exports/ when rendered. Never commit private source media or credentials. Verify ignore rules before writing outputs.
