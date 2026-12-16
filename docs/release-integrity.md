# Release and deployment evidence

Record the immutable tag or approved deployment revision, native CI on its
source commit, the exact build and its artifacts, their digests, the release
or deployment receipt, and the result of reading the public endpoint.
Keep CI, build, download integrity and environment acceptance as separate
fields. Select the required evidence by distribution type.

| Distribution | Evidence |
| --- | --- |
| Web or GitHub Pages | Current trusted main revision or an approved deployment revision, same-run artifact, deployment receipt and public route fetch. Verify a content digest or a source-bearing manifest |
| Windows desktop | CI and Windows package run, installer and portable archive checksums, platform signing status, and the project's install or upgrade acceptance |
| Android APK | Production signing identity fingerprint, APK digest, native emulator acceptance, and independent device verification where the channel requires it |
| Browser extension | Packed archive digest, production manifest and permissions inspection, Chromium acceptance and store evidence when applicable |
| Rust, Python or Node.js CLI | Registry or Release package checksums, supported runtime smoke test plus package inventory and license notices |
| Multi-repository release | Explicit repo-to-tag and release-to-asset manifest, native CI per component and target-specific joint validation |

Use the evidence verifier against the Phase 1 deployment receipt to validate
the two existing public Windows release packages. It checks the source SHA,
native CI, publication workflow, asset SHA-256 values and checksum manifest.
The digest establishes byte identity. Keep signer verification, attestation,
SBOM and reproducibility as distinct evidence.

For a future public binary trial, create an attestation in the existing final
build job after the final bytes are available. Grant OIDC and attestation
permissions at job scope. Verify the downloaded subject with
`gh attestation verify` and pin the repository and signer workflow. GitHub's
plan requirements differ for private repositories. Continue to validate
platform signatures and APK certificates under existing product policies.
[GitHub artifact attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations)

Generate an SPDX or CycloneDX SBOM from the resolved graph when dependencies
are shipped to users. Tie its digest to the binary or platform variant.
Consider independent rebuilds for small CLIs with pinned toolchains and
deterministic packaging. Record differing digests and known non-determinism.
Keep genuine release-specific device and human waiver evidence.
