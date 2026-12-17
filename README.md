# Portfolio Governance

Maintenance policies, audit tools and CI checks for public repositories owned by [styayur](https://github.com/styayur).

[简体中文](README.zh-CN.md) · [Repository admission](docs/repository-admission.md) · [Documentation](docs/documentation.md) · [Automation](docs/automation.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [MIT license](LICENSE)

Ordinary merge control is native GitHub CI, rulesets, Dependabot, and auto-merge. This repository does not provide a required Evidence Gate or a model review.

## Current controls

- Each repository keeps its own CI and required status checks.
- `native-automerge.yml` may enable GitHub auto-merge for the owner and for Dependabot patch or minor updates. It does not bypass rulesets.
- Workflow, CODEOWNERS, and Dependabot configuration changes are not auto-merged.
- CodeQL stays in `self-governance.yml`.
- Repository categories are `ACTIVE` and `LOW_ACTIVITY`; both use the same
  [native governance lifecycle policy](docs/native-governance-lifecycle.md).

## Retired

The reusable Evidence Gate and its AI review job are not executable workflows. The historical workflow is kept at `evidence/retired/reusable-portfolio-gate.yml`. Do not call it from other repositories.

## Project

- Styayur Portfolio is a restricted maintainer board. Authorized maintainers can open it from GitHub Projects.
- Scope: all public owned repositories.
- `styayur/site` is excluded and its existing project items are archived.

## Evidence

Scheduled and dispatched audits write machine-readable artifacts under `evidence/` in workflow runs. Required record states are `PASS`, `FAIL`, `BLOCKED`, `NOT_APPLICABLE`, and `NOT_VERIFIED`.

Scores never override a security blocker, missing evidence, an unavailable native runner, a paid-provider authorization gap, or a failed real-world acceptance test.

## Retired CodeForge integration

CodeForge integration is retired across active repositories. Do not add CodeForge PR, main-branch or release checks, required statuses, or automation dependencies. Preserve native CI, tests, security checks, branch protection and release verification. Historical evidence and the CodeForge Engine product remain available.
