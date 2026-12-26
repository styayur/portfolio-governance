# Native governance lifecycle

The only governance categories are `ACTIVE` and `LOW_ACTIVITY`. The repository
owner assigns them manually. They express maintenance priority; they do not
change maintenance eligibility, security controls, CI requirements, or merge
permissions. Existing repositories default to `ACTIVE`; TinySTT, Whinset and
Codex Mode Switcher are explicitly `LOW_ACTIVITY` and receive the same maintenance
policy. Whinset retains its roadmap; neither low-maintenance tool receives large
feature development as part of the current portfolio consolidation.

Both categories use the policy in
[`policy/repository-lifecycle.json`](../policy/repository-lifecycle.json):

- Dependabot checks for ordinary updates at 09:00 Asia/Singapore on the 1st and
  15th of each month, with a limit of three ordinary version PRs per ecosystem
  configuration entry.
- Repository-local policies determine whether compatible patch or minor updates qualify for native auto-merge subject to existing CI,
  Rulesets, and trust-root restrictions. A group name is not compatibility
  evidence; mixed major metadata or complex failures remain `BLOCKED`.
- Ordinary major upgrades do not auto-merge. Existing compatibility constraints
  on dependencies remain in force.
- Dependabot alerts and security updates stay enabled. Security PRs retain their
  separate GitHub queue. Product vulnerabilities remain security risks and do
  not invalidate a correctly enforced governance architecture by themselves.
- There is no LLM governance runtime or automatic repair bot.

TinySTT's former maintenance pause is removed: both its Cargo and GitHub Actions
entries use an ordinary PR limit of three. Low activity never justifies a zero
ordinary-update limit or disabled security mechanisms.

Archived is an owner-controlled GitHub repository state, not a lifecycle
category. No activity threshold, scheduled workflow, or script may archive,
unarchive, or pause maintenance on a repository. This policy introduces no
periodic lifecycle workflow or automatic classification engine.

Historical reports remain immutable snapshots. Explicitly deferred historical
post-merge verification is recorded as `DEFERRED_NOT_VERIFIED`, not as success.
Deferral does not change Required Checks for new pull requests. A known failed
check and an in-progress check keep their recorded states. This limited
closeout does not dispatch historical CI, automatically fix vulnerabilities, or
automatically archive repositories.


## New public repositories

GitHub provides live repository discovery for portfolio audit and Project sync.
Review default-branch CI, branch protection, security scanning, private disclosure
and production source during admission. Record the repository-specific production
and policy links in [repository admissions](../policy/repository-admissions.json).


## Phase 2 checks and evidence

See the [retired dependency pilot](dependency-pilot.md), the
[repository admission profiles](repository-admission.md), and the
[release integrity evidence](release-integrity.md).

Preserve each portfolio snapshot in its dated directory. Generate and verify
a SHA-256 manifest with `scripts/governance_evidence.py`. Store a second
verified copy on a separately controlled local volume or approved backup.
Restore a copy to an empty directory and verify its manifest before relying on
it. Keep private repository details on authorized storage.

## Open pull requests

The weekly Portfolio audit uses its paginated public PR inventory, including
drafts and bot updates. Download pr-follow-up.json from the workflow artifact
and review the flag counts in the job summary.

For each long-running PR, add a record to policy/pr-retention.json keyed by
styayur/repository#number. Record the full head SHA, reason to keep the change,
specific blocker, observable resume condition, next action and evidence URL
in that public repository. Keep private data out of these notes. Remove resolved
records during review. The report includes only open PRs.

Use the branch policy thresholds against PR creation time. Untracked items
need justification at 14 days. At 30 days review even documented work.
A changed head invalidates the previous note immediately. Recheck the diff
and current CI before renewing it. Unavailable API data is reported separately.
A documented note never certifies CI, human acceptance or deployment authority.

Keep failed experiments reachable. Before closing an overlapping PR, verify
ancestry or compare the affected files and link the surviving evidence.
Check the actual base, rulesets, CodeQL configurations and Pages source before
merging. A neutral scan with missing configurations requires investigation.

## Recover denied audit reads

Use the same run’s `app-permissions.json`, `audit-scope.json` and summary.
Detailed permission gaps stay on the runner. The inventory retains every original
error and still fails incomplete collection. Missing optional permissions
without a matching denial do not justify a grant.

| Read-only repository permission | Token field | Evidence |
| --- | --- | --- |
| Administration | `administration` | Branch protection, Actions permissions and default CodeQL setup |
| Code scanning alerts | `security_events` | Alerts and analyses |
| Dependabot alerts | `vulnerability_alerts` | Open dependency alerts |
| Secret scanning alerts | `secret_scanning_alerts` | Open secret alerts |

For `UNAVAILABLE`, compare the [App registration](https://github.com/settings/apps)
and [installed App](https://github.com/settings/installations). Keep secret alert access frozen. Escalate other missing reads to the owner. The installation owner
must approve new permissions. For `REQUESTED_BUT_DENIED` verify the selected
repositories, feature availability and endpoint requirements before changing
any grant. Investigate unknown endpoints separately. Never substitute a
personal token in the workflow.

Rerun Portfolio audit on main. Verify the new requested permissions and
endpoint results, including CodeQL coverage at the default branch SHA.
An empty denial report alone cannot certify complete collection. Keep
missing scans and feature errors visible even after access is fixed.

[Endpoint permissions](https://docs.github.com/en/rest/authentication/permissions-required-for-github-apps)
and [installation approval](https://docs.github.com/en/apps/maintaining-github-apps/modifying-a-github-app-registration)
