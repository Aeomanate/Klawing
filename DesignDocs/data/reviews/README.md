# Current review state

`GDD.json` and `TDD.json` are the only current discussion snapshots. Save from the browser with **Save to project** and commit the changed file. `retired_questions.json` is a separate permanent registry of removed issue IDs; it is not a discussion snapshot and must be updated whenever a question card is removed. Never reuse a retired ID or reference it from current GDD/TDD sources. Git stores discussion history; do not add timestamped copies or an `archive/` of repeated snapshots.

For AI review, copy only open discussions from the browser as context. Apply accepted corrections directly to the canonical Markdown documents and update the discussion text/status through the normal review workflow. There is no AI-response import step. Closed discussions remain stored but are excluded from chapter/paragraph matching and inline annotations.

The compact format intentionally omits document revision (it lives in `data/project.json` and is attached only to AI exchange packets), generated HTML anchors, table/row indexes, repeated project/document fields on each patch, export timestamps, and duplicate chapter labels. New targets store the normalized source-block hash and semantic block type; legacy targets may omit the type until they are re-saved. Chapter paths and paragraph numbers are dynamic hints; the chapter title is the durable association. Matching verifies the block hash and text inside that chapter, including table rows and image alt text. If the source block changes, the discussion falls back to the chapter heading.


## Reading progress

`GDD.reading.json` stores the user's chapter checkboxes and per-chapter baseline hashes. It is separate from discussion patches but is also Git-tracked. `baselineBlocks` stores hashes and block kinds for the last user-read state; `baselineRevisions` records the document revision at which each chapter was last marked read. The first six GDD chapters were marked read against revision `2.43.87`; later chapters remain unread. A changed chapter is automatically unchecked, and changed/new paragraphs and table rows receive `E`/`N` markers. Checking a chapter records its current hashes as the new baseline. TDD does not use this GDD reading-progress file.

The browser's **Save** button writes discussion changes immediately to the canonical `GDD.json` or `TDD.json` using an atomic, pretty-printed JSON write. Reading checkboxes are saved immediately to `GDD.reading.json`. The copied AI exchange is temporary context only; it is never the canonical storage file.


## Review workflow and formatting

Discussion messages are stored as separate JSON objects with their original `text` including hard newline characters. The canonical file is pretty-printed with two-space indentation and saved atomically; the browser recovery draft is asynchronous IndexedDB only and is not a substitute for the project file. Do not import a copied AI exchange as a replacement for the canonical review history.
