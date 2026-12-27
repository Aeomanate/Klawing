# Klawing agent index

This index owns the target repository's mandatory reading order. Shared Harness policy and procedures remain owned by the Harness submodule.

## Mandatory start

1. When working from a generated Harness work-context package, read its root `INDEX.md` and `manifest.json` first. Verify the exact target commit, pinned Harness commit, and selected Harness workflow commit before relying on the package.
2. Read the Harness index at `.harness/INDEX.md` (or `harness/INDEX.md` inside the generated package) and follow its complete mandatory reading order. Do not reproduce that order here.
3. Read this repository's [entry-point instructions](AGENTS.md).
4. Read [the target workflow index](.ai/workflows/README.md) and every workflow it lists.
5. Read the root [project overview](README.md) when the task affects product scope, architecture, build, or user-facing behavior.

## DesignDocs work

Before editing, reviewing, or changing workflow behavior for GDD/TDD:

1. Read [DesignDocs/AGENTS.md](DesignDocs/AGENTS.md).
2. Read [DesignDocs/README.md](DesignDocs/README.md).
3. Read [the review and reading-state record contract](DesignDocs/data/reviews/README.md).
4. Read [the open quality backlog](DesignDocs/docs/QUALITY_BACKLOG.md).
5. Read [the changelog index](DesignDocs/changelog/README.md).
6. Inspect the relevant canonical GDD/TDD sections, every related review card and message, and the applicable implementation/test references.

`DesignDocs/data/source/GDD.md` and `DesignDocs/data/source/TDD.md` are canonical. Generated HTML, release archives, and review materialized views are outputs; append-only card/message/event records remain the review-history source.

## Target-owned workflows

- [Repository snapshot workflow](.ai/workflows/REPOSITORY_SNAPSHOT.md) owns the Klawing-specific exact-head source snapshot trigger and installer.
- DesignDocs build, validation, release, and editor procedures remain owned by [DesignDocs/AGENTS.md](DesignDocs/AGENTS.md) and [DesignDocs/README.md](DesignDocs/README.md).

## Authority boundaries

- Harness owns shared policy and reusable procedures.
- Klawing owns product behavior, domain-specific document rules, tests, and target workflows.
- User decisions own unresolved gameplay and review outcomes. An assistant proposal or an unanswered comment is not an approved design decision.
- Keep task state in `.ai/tasks/`; keep durable gameplay and technical decisions in GDD/TDD; keep the current open review work in the quality backlog.
