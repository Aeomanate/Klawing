# Review and reading-state storage

Review history and reading progress are append-only Git records. The editor never rewrites a document-wide JSON snapshot.

## Review discussions

Each document has its own record directory:

- GDD/cards/<review-id>.json and TDD/cards/<review-id>.json store immutable card identity, kind, initial status, target, and creation time.
- GDD/messages/<message-id>.json and TDD/messages/<message-id>.json store one discussion message each, including author, role, text, and timestamp.
- GDD/changes/<event-id>.json and TDD/changes/<event-id>.json store status changes, target rebindings, and deletion tombstones.

The browser sends only new records. Existing card/message files are never rewritten. Concurrent comments add different paths and merge normally; a reused ID with different content is rejected instead of overwriting history. When two branches change the same status, both events survive and the materialized view deterministically selects the latest timestamp, then event ID.

The editor materializes these records when building a document. Closed discussions remain stored but are excluded from chapter/paragraph matching and inline annotations. Copy open reviews for AI exports only open discussions as temporary chat context; that export is not canonical storage.

retired_questions.json remains a separate permanent registry of removed issue IDs. Never reuse a retired ID or reference it from current GDD/TDD sources.

## Reading progress

GDD.reading/events/<event-id>.json stores one immutable reading change: chapter-known state, last-read baseline, chapter completion, paragraph mark, or table-row mark. A paragraph or row toggle does not rewrite other marks or another chapter. The runtime materializes the current state for the browser from these events. When a save response arrives, the browser applies only edits made after that request's snapshot onto the complete server state, per chapter field and paragraph/row key; it never replaces a whole chapter from a stale local copy. TDD does not use reading-progress events.

A baseline event stores block kinds and hashes from the last user-read state plus the document revision at which the chapter was marked read. A changed chapter is automatically unchecked; changed/new paragraphs and table rows receive E/N markers. Existing marks and baselines survive document revision changes.

## Migration record

The initial migration moved all committed review data without dropping IDs or discussion messages:

- GDD: 75 cards.
- TDD: 17 cards.
- Total: 92 cards and 177 messages (87 open, 5 accepted).
- GDD reading progress: 119 events covering 22 known chapters, 1 read chapter, 78 read paragraphs, 10 read table rows, and 8 baselines containing 229 blocks.

The former GDD.json, TDD.json, and GDD.reading.json monolithic snapshots are removed. There is no runtime compatibility or fallback reader for those formats.

The browser keeps an asynchronous IndexedDB recovery draft and a synchronous localStorage emergency copy. These are recovery aids, not canonical project state. Git is the collaboration and merge layer.
