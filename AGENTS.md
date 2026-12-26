# Klawing repository entry point

Read [INDEX.md](INDEX.md) before repository work. The generated Harness work-context package is the preferred session source: read its root `INDEX.md` and `manifest.json` first, verify the recorded target and Harness revisions, then follow its reading order.

Harness owns shared agent policy, reusable workflows, tools, and baseline CI. Follow `.harness/INDEX.md` for the complete shared reading sequence; do not copy those rules into Klawing.

Klawing owns its product documentation, target-specific workflows, and project facts. The canonical GDD and TDD are `DesignDocs/data/source/GDD.md` and `DesignDocs/data/source/TDD.md`. Before changing either, follow the DesignDocs reading sequence in [INDEX.md](INDEX.md), including `DesignDocs/AGENTS.md`, the project README, review-record layout, and quality backlog.

Use the target-owned exact-head snapshot procedure in [REPOSITORY_SNAPSHOT.md](.ai/workflows/REPOSITORY_SNAPSHOT.md) when a repository source snapshot is required. Do not replace it with an unpinned archive.

Do not create duplicate status summaries or a WORK_STATUS file. The open quality backlog and per-release changelog remain the maintained DesignDocs records. Never change a user review item's status to accepted or rejected without the user's explicit decision.
