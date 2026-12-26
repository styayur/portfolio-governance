# Dependency maintenance pilot

The [archived observer](../evidence/retired/dependency-pilot.yml) sampled
two repositories. It could not enable merges, alter permissions or deploy.
The following criteria describe historical observations. For current changes,
use [repository-local native checks](native-governance-lifecycle.md).
An observation describes the recorded commits at collection time. Never
replay a stored `WOULD_ALLOW` as permission to write.

## What qualifies

* A single GitHub-verified Dependabot commit must have the current default
  branch as its only parent. Check the bot account ID, login, account type,
  repository, refs, open state and mergeability. Reject drafts, stale bases,
  existing merge requests and any new commit.
* Compare complete root trees and immutable blobs. Reject mode changes,
  renames, extra paths, truncated responses and changes to the reviewed
  workflow tree. Require a fresh review of that tree if a workflow changes.
* Python development pins are proposed separately. The supported change
  preserves every byte apart from the patch version on one reviewed pin.
  The maintenance schedule, cooldown and existing security lane remain in place.
* The Rust pilot only considers the reviewed display dependency `colorchoice`
  in the pinned manifest. Require a single reachable leaf in both v4 lock
  graphs. Reject ambiguous names, altered registry sources, changed edges,
  other package changes and unchanged checksums. Native Cargo verification
  and the versioned inventory gate remain mandatory. A lock-only proposal
  that leaves the inventory stale stays on hold. A static graph comparison
  cannot prove feature or runtime compatibility.
* Check the effective strict rules, exact contexts and expected app, active
  Ruleset ID and absence of bypass. If the token cannot see bypass actors,
  require an authorized read before any positive decision. Never raise token
  privileges to obtain a green observation.
* Require the latest native workflow on each SHA and all its required jobs.
  Match each PR check to that workflow attempt, head, job ID and integration.
  Read the PR, baseline, rules and CI again. A missing, failed or inconsistent
  read prevents admission. A successful observation can contain only holds.

## Redacted Ruleset responses

The owner reviewed the active rules and empty bypass lists for the versions
in policy. The public fingerprint covers the Ruleset ID, source, target,
enforcement, conditions and all rules. A revision change, a visible bypass,
a missing endpoint or a failed integrity check blocks the observation.
Recheck both live settings and the version history before updating a pin.

GitHub can omit bypass fields for read-only observers. When those fields are
hidden, admission is always `BLOCKED`. With a matching timestamp and fingerprint,
healthy native CI and exclusively explicit high-risk refusals, the read-only
collector can complete with `HOLD_ONLY`. This result is never a pass for eligibility.
A patch, an unknown proposal or an empty list cannot use this exception.
A future operator must require fresh and complete live authority, a
`PASS` repository result and an exact `WOULD_ALLOW` decision, irrespective of
the workflow exit code.

## Verification after a merge

The operator must repeat the live checks immediately before a separately
authorized native operation. Bind it to the expected head under strict branch
rules. Abort on drift. Verify the resulting commit, parent, tree, merger
identity and native main jobs. A manual merge and a native auto-merge request
are separate events. Record the actual method and evidence for each.

A GitHub Actions token can merge without triggering the usual push workflows.
Record the missed push and dispatch only the reviewed verification workflow
on main while its tip equals the merge commit. Confirm the dispatched run
and each required job on that exact SHA. An absent or misbound run remains
unverified. Preserve the original failure and any successful retry.
[GitHub workflow triggering](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow)

Workflow updates, signing, deployments, groups, toolchains, security updates
and major or minor updates stay with maintainers. Review group reachability,
features and inventory before deciding whether to split.
