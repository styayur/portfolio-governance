# Contributing

Start interactive work in a GitHub Codespace. Keep the change scoped to the governance contract or one repository at a time.

Before opening a PR:

```bash
python3 -m pytest -q
python3 -m compileall -q scripts tests
git diff --check
```

Do not add secrets or private data. Do not weaken a gate to make a PR pass.

Pull requests run the repository's normal GitHub checks. Verify the current head,
required checks and resolved discussions before a squash merge. Use the
authenticated maintainer path for workflow, permission and signing changes.
Keep retired automation out of live workflows.
