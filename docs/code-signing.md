# Code signing policy

Lantern Leaf Café's current Windows release is unsigned. The project is preparing to apply for [SignPath Foundation](https://signpath.org/) code signing. Any use of its service is subject to approval and its [eligibility requirements](https://signpath.org/terms).

The original code is MIT-licensed. Artwork and original audio retain [separate rights](../ASSET-LICENSES.md). Eligibility for the complete game package needs confirmation from the signing provider.

## Maintainer responsibilities

The repository owner, [Afnath Ahamed](https://github.com/afnath-ahamed), currently serves as the code maintainer, reviewer and release signing approver. Contributions from other authors require maintainer review. The maintainer reviews changes to game code, build scripts, dependencies and CI configuration and manually approves each future production signing request.

All accounts involved in signing must have multi-factor authentication enabled.

## Release procedure

1. Review and merge changes to the repository's release source.
2. Run the [Windows build workflow](../.github/workflows/windows-release.yml) on a GitHub-hosted runner using the committed build script and dependencies.
3. Confirm the executable version matches the intended release tag and the tests and package verification pass.
4. When a trusted signing service is configured and approved, request signing of the project executable from the workflow artifact. The maintainer must review and approve the request.
5. Verify the signed executable, create a release ZIP and checksum from the signed file, test the final artifact and publish it through GitHub Releases.

Only the project's own authorized builds may be submitted for signing. Third-party binaries keep their own signing identities. Signing credentials must remain in the signing provider or protected CI secrets.

The game's data handling is described in the [privacy policy](../PRIVACY.md).
