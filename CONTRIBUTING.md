# Contributing

This is a small project, so keep changes easy to read and easy to verify.

## Working Style

- keep business logic in [`src/credit_migration_lab`](src/credit_migration_lab), not in notebooks
- add or update tests when a model formula changes
- prefer intermediate tables over clever one-liners when the math matters
- update the README or methodology note if a change moves the baseline numbers

## Local Checks

```bash
make check
make report
```

## Pull Requests

Before opening a PR, make sure the description answers these three questions:

1. What changed in the model or repo behavior?
2. How was it checked?
3. Did any baseline metrics move?
