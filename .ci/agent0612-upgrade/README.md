# 0.6.11 to recovered 0.6.12 upgrade admission

This is preparation only, not an upgrade result and not an installer delivery.

- Exact historical baseline: source 6a804c73717723cf8369c6bd5c9db26c72840dfd, tree f84f8567cb4210ed919abc82d9448f40d1aded22, run 48014475393, EXE 92543488 bytes, SHA-256 7cccf695bac89672a6b9d76d00c480711721fd7f6a3828cd99b874c628c9ad2b. The prior encrypted artifact is no longer listed. Prefer the original owner's retained copy; no unencrypted public upload.
- Current new source: b74a5aa06c83c1d7f5927c8d4889f5933aa5edae, tree eb71d314d40bc847bd3075466967b67c1b558147. Source regression run 48821295534: 310 passed, zero failed, two skipped. Native run 48825481437 must pass before upgrade qualification.
- The old source's 4 MiB delta budget cannot admit the 4252293-byte security-serviced PowerPoint delta. The new source admits up to 4325376 bytes only for the exact serviced EDIT target. Do not copy that ZIP into a frozen 0.6.11 build, disable NuGet audit, or change the old source while claiming it is frozen.
- A nonhistorical baseline is rejected by default. Explicit admission requires the existing verified build receipt for the exact frozen old commit/tree. A patched old source is a different test baseline and must not be passed off as the historical release.
- The previous combined workflow prepared for a2538a484 and the failed native run 48818488524 is obsolete. Do not submit its request.
- No automatic publication, product acceptance, or independent acceptance. Real Office COM and exact installed upgrade remain distinct gates.

The witness uses the original upgrade owner with its exact blob identity and tests cold draft readback, cross-version rollback, reupgrade, four preserved stores, shortcut identity and uninstall. Its own self-tests and Windows execution are still required.
