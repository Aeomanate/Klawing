# Local translation cache

Translation data is stored locally in `.local/translation/cache.sqlite3`. The directory is ignored by Git and is not part of release archives. Do not commit translation records, snapshots, model responses, or machine-specific cache files.

The SQLite cache uses content-based identity: project, document, target language, source hash, context hash, block type, and prompt version. The declared document version is deliberately excluded from the reusable block identity, so unchanged paragraphs survive later Git revisions. Changed source text or relevant context creates a new record. Old records remain available until LRU eviction.

For each document version and target language, the local database stores a translation snapshot with its own `tv2-...` identifier, source Markdown SHA-256, completion state, and translated/total block counts. The snapshot is local metadata; Git continues to version only canonical Markdown, project metadata, and review state.

JSON import/export is an explicit portability mechanism. It should be used only when a translation cache must be moved to another workstation. Never commit exported cache files to the shared repository.
