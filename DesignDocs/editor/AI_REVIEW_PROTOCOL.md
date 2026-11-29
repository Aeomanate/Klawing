# Manual AI review protocol

The exchange is manual: local browser ↔ ordinary chat. Do not use API keys, cloud services, MCP, agents, browser extensions, or automated integrations. Before reviewing, read the host project's root `AGENTS.md` and the relevant document sections.

## Send open discussions

1. Click **Copy open reviews for AI** in the relevant document.
2. Paste the compact JSON into the chat as context. It contains open discussions for one document and its current revision only.
3. Do not attach the full repository review-state file unless explicitly requested; closed history is not needed for routine review. The clipboard JSON is not a file to import back into the editor.

## AI processing rules

1. Read the canonical Markdown and related sections in both GDD and TDD before proposing changes.
2. Preserve the meaning, terminology, and unresolved status of every user comment. Distinguish direct user decisions from assistant proposals.
3. Separate editor defects that can be fixed immediately from content proposals that require the user's decision.
4. Apply only accepted corrections directly to canonical Markdown. Keep unresolved proposals open and do not mark discussions accepted or rejected on the user's behalf.
5. Do not delete a discussion because its paragraph or chapter cannot be found. Preserve its original chapter title/path; the editor will show it as unlinked.
6. Check all dependent sections and the other design document before changing a mechanic, parameter, formula, or implementation contract.

## Apply changes

1. Make approved changes directly in canonical Markdown and relevant editor source files.
2. When the discussion text or status itself changes, update the corresponding review card in the editor and use **Save to project**.
3. Commit canonical Markdown, editor changes, tests, and the single current review-state file. Git stores previous versions; do not create timestamped exports or duplicate snapshots.

## Stored review format

The repository stores one compact snapshot per document. It contains only project/document identity, discussion IDs and statuses, chapter path and dynamic chapter/paragraph numbers, a short source quotation, source-block hash/type, and messages with authorship and timestamps. Generated HTML anchors, table indexes, duplicate version fields, export timestamps, and redundant section labels are not stored. Chapter and paragraph matching is recalculated at runtime.
