# Contributing

## Branches

| Branch | What it is | Who merges into it |
|---|---|---|
| `develop` | where work comes together | your pull requests |
| `main` | **production**: the server runs what `main` builds | releases from `develop`, and `hotfix/*` |

1. Branch from `develop`: `feat/<name>`, `fix/<name>`, `chore/<name>` or `docs/<name>`.
2. Open the pull request **against `develop`**. CI must pass and someone else reviews it.
3. A maintainer releases `develop` into `main` (see [`deploy/README.md`](deploy/README.md#release)).

A pull request against `main` from any other branch fails the "Release guard" check.

## Commits

[Conventional Commits](https://www.conventionalcommits.org/), in English, one change per commit:
`fix(auth): limit wrong registration codes per e-mail`. The type says what kind of change it is
(`feat`, `fix`, `perf`, `refactor`, `test`, `docs`, `chore`, `ci`, `build`), the scope says where.

## Urgent fixes

When production is broken and `develop` cannot ship yet: branch `hotfix/<name>` from `main`, open
the pull request into `main`, then open one from `main` into `develop` so the next release keeps it.
