# Contributing

## Forking and setup

1. Fork this repository on GitHub.
2. Clone your fork and follow the "Setup — run from zero" section in the root `README.md`.
3. Never commit `.env` — it's gitignored. Use `.env.example` as the template.

## Branching

Branch off `main`, name branches by type/short-description:

- `feature/<short-description>` — new functionality
- `fix/<short-description>` — bug fixes
- `chore/<short-description>` — tooling, deps, docs, cleanup

Examples: `feature/quarter-comparator`, `fix/bse-pagination-retry`, `chore/update-readme`.

## Commit messages

Short, imperative, present tense — describe what the commit does, not what you did:

```
Add retry backoff to BseClient page fetches
Fix quarter detection for March fiscal-year-end calls
Update requirements.txt to pin curl_cffi version
```

One logical change per commit. Reference issue numbers where relevant (`Fixes #12`).

## Pull requests

1. Push your branch to your fork and open a PR against this repo's `main`.
2. Keep PRs focused — one feature or fix per PR.
3. In the PR description, explain *why* the change is needed, not just what changed.
4. Make sure `python -m tools.check_connections` passes locally and, if you touched the
   parser, `python -m tools.validate_splits` still looks sane before requesting review.
5. Be ready to address review comments — don't force-push over review history mid-discussion.
