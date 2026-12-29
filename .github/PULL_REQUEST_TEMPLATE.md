## Summary

<!-- What changed and why? -->

## PR title — Conventional Commits

The `pr-title` check requires a title in the form:

```text
type(scope): description
```

Allowed types: `spec`, `feat`, `fix`, `docs`, `ci`, `build`, `chore`, `refactor`, `test`, `perf`, `style`, `revert`.
Scope is optional. For a breaking change, add `!` before the colon and include a
`BREAKING CHANGE:` footer in the PR body.

- [ ] PR title follows `type(scope): description` (and `!` + `BREAKING CHANGE:` footer if breaking).

## Spec & schema checklist

- [ ] [`SPEC.md`](SPEC.md) and [`SPEC.ja.md`](SPEC.ja.md) are in sync.
- [ ] [`protocol.json`](protocol.json), [`operations.json`](operations.json), and [`errors.json`](errors.json) are consistent.
- [ ] No reused `errors.json` code; codes are unique `ABC123` values.
- [ ] No `message` or `message_ja` keys were added to [`errors.json`](errors.json).
- [ ] Any `disabled[]` or `deprecated` entry includes a migration path or advisory reference (`SNP-SA-...`).
- [ ] Branch flow checked: normal changes target `dev`; urgent patch / `SNP-SA-...` kill-switch only targets `main` via `hotfix/*`.

## Validation

- [ ] `python3 scripts/validate.py` passes locally.
