# Dependency maintenance pilot

The pilot observes the Python control plane and the Rust CLI in trucli.
GitHub rules and repository CI remain the merge authority. The control-plane
workflow runs from protected main and only calls read endpoints. It records the
PR commit, observed policy, decision and current default-branch CI. Run it
manually or inspect its scheduled artifact. It needs no production environment
or external write token.

The policy considers a single patch against an exact supported pin. A recent
successful check must match the observed PR commit and the integration named
by the strict native Ruleset. Require same-repository authorship and the
Dependabot account ID. Unknown rules, unexpected files, a stale base, a mutable
head during collection and missing checks leave the PR on hold. An observed
`WOULD_ALLOW` decision is an eligibility finding.

Group updates need their manifests, package count and runtime reachability
reviewed before merge. Prioritize security PRs and run the existing repository
checks. Review minor and major updates, toolchains, Actions and privileged
changes using the policy matrix. Deployment, signing and permission changes
also need the owner's explicit authorization.

A GitHub Actions token can merge a PR without triggering the usual default
branch push workflows. After an automation merge, inspect native checks on the
resulting default-branch SHA. Where the repository exposes a known
verification-only workflow, dispatch it on the current trusted default branch
and verify the returned run's SHA. Retain the missed trigger and the recovery
receipt. A site deployment requires its own authorization and evidence.
[GitHub workflow triggering](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow)

Review the pilot after it has observed representative patch proposals and
actual merge receipts. Additional repositories need a declared native CI
entry point, a protected branch and a verified post-merge route.
