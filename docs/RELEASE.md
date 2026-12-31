# Release Handbook (1.20+)

## Automated Windows build
Pushing a `v*` tag (or manually running **windows-release**) triggers `.github/workflows/windows-release.yml`:
1. installs Python + PyInstaller + Inno Setup, runs `scripts/build_exe.py` and `scripts/build_installer.py`;
2. starts `dist\melee\melee.exe serve` and probes `/health` and `/games`;
3. writes and verifies `dist/SHA256SUMS.txt` via `scripts/release_checksums.py`;
4. uploads the portable zip, installer and checksums as artifacts and attaches them to the GitHub Release.

## Checksums
```bash
python scripts/release_checksums.py write dist
python scripts/release_checksums.py verify dist
```
The manifest contains `<sha256>  <filename>` lines for `melee-portable-win64.zip` and `melee-setup*.exe`.

## Signing
`MELEE_SIGN_CERT` + `MELEE_SIGN_PASSWORD` wire `scripts/sign_windows.py` into both build scripts. Run `signtool verify /pa dist\melee-setup*.exe` before publishing. **Until a trusted certificate is issued, Windows artifacts must be labelled unsigned — never call them signed.** Self-signed certificates are not a substitute for public downloads.

## Manual release drill
1. Build → sign (if configured) → `release_checksums.py write` → `verify`.
2. Download the uploaded artifacts into a clean directory → `verify` → unpack portable zip → run `melee.exe serve`, check `/health` and `/games`.
3. Tag `vX.Y.Z` on all three remotes (GitHub / Gitee / GitCode) and verify `git ls-remote` refs.
4. Rollback: delete the tag/release on all remotes and re-point `main` only by a new revert commit (no force-push); keep the previous `SHA256SUMS.txt` in the release notes.

## Signing checklist
> Status: all three items remain open external blockers (v2.23.0 included) — no SignPath/OV/EV certificate or signing secrets exist in this repository, so no Windows artifact is claimed as signed. Tracked in `docs/archive/plans/2026-12-31-v2.23-remaining-work-plan.md`.

- [ ] Certificate from SignPath Foundation or equivalent OV/EV issuer configured as repository secrets
- [ ] `signtool verify /pa` passes on `dist/melee-setup.exe`
- [ ] Fresh Windows download shows a trusted publisher

Rollback: delete the tag/release on all three remotes; revert main by a new commit, never force-push.
