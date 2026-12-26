# Repository admission

Declare the verification profile in `policy/repository-admissions.json`. Select a
profile and record the default branch, lifecycle, native verification and its
required contexts, release and deployment routes, dependency update
ecosystems, observed scan policy and private reporting route. Set the default
workflow token to read-only and grant permissions on specific jobs.

| Profile | Admission |
| --- | --- |
| Software | Current native CI, branch protection and exact required contexts, scoped workflow permissions, applicable dependency and code scanning, and a distribution policy |
| Static site | Native CI with content or site checks, branch protection, deployment source and verified public output, plus scanning and dependency updates where applicable |
| Documentation | Default branch, lifecycle, least privilege and disclosure route. Add checks if a build, deployment or published source changes risk |
| Experiment | Default branch, owner and lifecycle. Record the supported checks, distribution status and any review exception |
| Archived | Archive state and any retained public artifacts. Current CI is optional |

Each exception names the control, reason, owner, review date and evidence.
The active profile requirements guide actual verification. Missing API
observations remain incomplete. Repository owners manage native settings
through GitHub. The control plane reads declared state and verifies it with
repository-native evidence.

OPin is the example for locked uv CI and protected Pages from main:/docs. Its
existing reporting policy provides GitHub private advisories and email.
Review the public name and numeric ID in [observation scope](../policy/observation-scope.json).
Confirm the owner and visibility against GitHub. On renames preserve the ID
and check lifecycle overrides, source checks and Pages paths. Audit and
Project sync stop on inventory drift. Verify both on main after merging.
