# Portfolio automation credentials

## Workflows

- `portfolio-audit.yml` runs weekly and uploads live public-repository evidence.
- `project-sync.yml` runs daily and mirrors open public issues and pull requests into the user-owned **Styayur Portfolio** Project V2.
- `self-governance.yml` runs the central policy tests.
- `reusable-portfolio-gate.yml` is retired. It is not an executable workflow; the historical copy is `evidence/retired/reusable-portfolio-gate.yml`.

## Audit evidence

Run `python scripts/audit_portfolio.py --output-dir evidence/current` for a public
inventory. The scheduled workflow collects into a fresh runner temporary
directory identified by run ID and attempt, then uploads `portfolio-inventory.json`,
`raw-github.json`, and `audit-summary.md`. Local `evidence/current/` output is
gitignored. Historical snapshots remain available in `evidence/baseline/`.

Collection status in `meta.status` is `COMPLETE`, `PARTIAL`, or `FAILED`. API
errors retain their category, HTTP status and command exit code in `api_status`
and the raw evidence. Only a successfully decoded list has an alert count,
including a genuine zero. Literal secret-scanning credential values are omitted
from evidence. Collection failures return a nonzero process exit code.
The contract validation step accepts consistent partial evidence, while the
failed collection step keeps the workflow failed.

Each repository's `codeql_coverage` binds analysis evidence to the sampled
default branch SHA and ref. Its status is `SUCCESS`, `MISSING`, `FAILED`,
`PENDING`, `PERMISSION`, `DISABLED`, `NOT_APPLICABLE`, or `ERROR`. The reason and
supporting analyses, current workflow runs, default setup and API errors remain
available for review. Current workflow failures, queued runs and stale analyses
retain their respective outcomes.

`current_analysis_count` and `successful_analysis_count` describe current
commit analyses, with `null` for unavailable counts. `language_coverage` records
detected, configured, analyzed and missing languages, with `COMPLETE`, `PARTIAL`, `MISSING`, `UNKNOWN`, or
`NOT_APPLICABLE` status. Expected languages combine supported repository languages,
GitHub Actions workflows and configured default-setup languages. Unidentified
analysis languages retain their IDs for review. A Python-only analysis in a
repository with workflows reports `PARTIAL`, with `actions` missing and overall
coverage `MISSING`. Portfolio totals expose both current-analysis presence and
language coverage. Collection completeness and CodeQL coverage have independent
status fields.

For unknown or incomplete language categories, the audit reads the existing
current successful analysis with the `application/sarif+json` media type.
Recognized CodeQL query packages establish the analyzed languages, including
multiple languages within one analysis. `language_evidence` retains the analysis
ID, SHA, ref, endpoint, package names and canonical JSON SHA-256 digest.
Library packages and workflow language declarations cannot establish coverage.
SARIF read failures retain their API error classification.

Archived repositories have coverage `NOT_APPLICABLE` with reason
`REPOSITORY_ARCHIVED`. Explicit disabled or archival-unavailable responses from
security endpoints remain in raw evidence and `api_status`, and appear in
`meta.expected_unavailable_endpoints`. Other failures, including permission
errors and ambiguous 404 responses, still make collection `PARTIAL`. A missing
workflow file is classified `ABSENT` only when a complete tree at the sampled
default SHA confirms its absence.

Self-governance analyzes Python, Actions and the JavaScript App permission helper
through the existing workflow. The required `security CodeQL` check succeeds
after every matrix job succeeds.

## Authentication

The audit reads the existing App installation permissions, records them in
`app-permissions.json`, and requests a token containing the granted audit
permissions at read level. The helper uses the configured App client ID and
private key. Missing read grants remain explicit in the artifact and API
failures retain their classification. The installation's authorization controls
which reads can succeed.

The project sync uses a hybrid, least-privilege model:

1. A GitHub App installation token reads repository metadata, issues, and pull requests across `styayur` public repositories.
2. `PORTFOLIO_PROJECT_TOKEN` is a classic personal access token with only the `project` scope. It is used only for GraphQL access to the user-owned Project V2.

GitHub's platform currently does not grant fine-grained personal access tokens or installation tokens access to Projects V2 owned by a user account. This is why the project mutation uses the narrowly scoped classic token rather than claiming full GitHub App coverage.

## Stored configuration

- Variable: `PORTFOLIO_APP_CLIENT_ID`.
- Secret: `PORTFOLIO_APP_PRIVATE_KEY`.
- Secret: `PORTFOLIO_PROJECT_TOKEN`.

The app installation is limited to `styayur` and all current/future repositories owned by that account. Repository permissions are read-only except Projects, while the classic token is restricted to the `project` scope.

## Rotation

- The classic project token expires **2027-02-06**. Rotate it before expiry and update `PORTFOLIO_PROJECT_TOKEN`.
- Rotate the GitHub App private key through **Settings → Developer settings → GitHub Apps → Styayur Portfolio Governor Actions → Credentials** and update `PORTFOLIO_APP_PRIVATE_KEY`.
- Expiry or missing secrets must fail the scheduled workflow closed; they must never be converted into a PASS result.

## Residual limitation

A GitHub App installation token cannot perform the user-owned Project V2 mutation in this setup. The GitHub App is therefore used only for installed-repository reads; the project mutation remains dependent on the explicitly scoped classic token and its rotation.
