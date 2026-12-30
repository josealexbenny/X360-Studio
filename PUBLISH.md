# Publish X360 Studio 0.8.0-rc2

Use a fresh copy of the extracted source directory. Keep ~/X360-Toolkit-Workspace-v02 outside the repository. These steps assume a new GitHub repository named X360-Studio. If that name already exists under your account, stop and review it before choosing a remote. Never force-push over an existing project.

## 1. Review the source and rights

The archive includes the installer, engine integration, layout sample, artwork, documentation and tests. It fetches the host and other third-party components separately. Review [Dependencies](Dependencies.md) and [Use](Use.md). Check rights to share the icon and adapted scripts, especially Engine/template/prepare.py and Engine/template/source/presets.py. The recipe's permission to use and modify it leaves redistribution unconfirmed. Verify that with the original author or replace any component lacking permission. Check the pinned Wolverine host terms too. Keep upstream source, downloaded libraries, generated files and game software outside Git.

No repository licence was chosen for you. Once you have confirmed permissions, add your approved LICENSE and any required notices. package.py includes LICENSE, NOTICE and THIRD-PARTY-NOTICES.md when present. Add other required files to its explicit list. Read [GitHub licensing guidance](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository). Review every file before uploading.

## 2. Verify locally

Open full Xcode once, install its iOS platform and select the intended Xcode. With Homebrew installed, run the following in Terminal. You can omit packages already installed.

```bash
brew install gh node python cmake ninja pkgconf
cd "$HOME/Downloads/X360-Studio-0.8.0-rc2"
xcrun --sdk iphoneos --show-sdk-version
bash verify.sh && python3 package.py
(cd dist && shasum -a 256 -c X360-Studio-0.8.0-rc2.zip.sha256)
bash "Install Studio.command"
```

Require the Mac compilation and Apple SDK checks to pass. Test the ZIP from dist in a clean macOS account with no existing workspace. Run guided setup including XeniOS graphics and check Setup → Run checks. Verify first download, a build, reuse of the extraction and a second launch. Test your own signed IPA on a device in a separate container. Try both new icons, a custom label, all three text modes, input mapping, Undo, Cancel, Done, layout switching, export, import, relaunch and save/load. Ensure legacy layouts reopen and previous builds still launch. Keep the results for the release notes.

## 3. Stage a new repository

Use a fresh Terminal session in the extracted source directory. Confirm the account and Git commit identity. Never paste access tokens into a tracked file. GitHub Actions workflows require an account allowed to push workflow files.

```bash
cd "$HOME/Downloads/X360-Studio-0.8.0-rc2"
gh auth login --web --git-protocol https
gh auth status
gh auth setup-git
git init -b main
python3 -B - <<'PY'
import package, subprocess
names = package.paths + [n for n in ('LICENSE','NOTICE','THIRD-PARTY-NOTICES.md') if (package.root/n).is_file()]
subprocess.run(['git','add','--',*names],check=True)
PY
git diff --cached --name-only
git diff --cached --stat
git diff --cached --check
git status --short
```

Review the staged contents with git diff --cached. Resolve any unexpected paths or whitespace errors. Keep .github and .gitignore. Verify the release notes, licence, notices and dependency URLs. After reviewing, create a private staging repository with [GitHub CLI](https://cli.github.com/manual/gh_repo_create).

```bash
git commit -m "Prepare X360 Studio 0.8.0-rc2 for iOS and iPadOS"
gh repo create X360-Studio --private --source=. --remote=origin --push \
  --description "Build iPhone and iPad test apps from authorized Xbox 360 software on Apple Silicon. Includes editable touch layouts."
gh repo view --web
```

## 4. Check the exact commit

Open Actions → Studio checks. Review both Linux and macOS jobs. If a hosted runner was unavailable, rerun the failed job. If a build fails, resolve the first failed step and push a reviewed commit. Recheck the ZIP if any files change. Check Issues is enabled in repository settings.

After green checks and local device validation, run the following from the main branch. Stop if the remote commit differs or the working tree has changes. Package directly from tracked files to keep your local workspace out of the release.

```bash
(
  set -euo pipefail
  git fetch origin main
  test "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)"
  test -z "$(git status --porcelain)"
  stage="$(mktemp -d)"
  git archive HEAD | tar -xf - -C "$stage"
  bash "$stage/verify.sh"
  python3 "$stage/package.py" "$PWD/dist"
  (cd dist && shasum -a 256 -c X360-Studio-0.8.0-rc2.zip.sha256)
  git tag -a v0.8.0-rc2 -m "X360 Studio 0.8.0-rc2"
  git push origin refs/tags/v0.8.0-rc2
  gh release create v0.8.0-rc2 --verify-tag --draft --prerelease \
    --title "X360 Studio 0.8.0-rc2" --notes-file RELEASE-NOTES.md \
    dist/X360-Studio-0.8.0-rc2.zip dist/X360-Studio-0.8.0-rc2.zip.sha256
)
```

If draft creation fails after the tag push, check the tag and existing releases before repeating just the gh release create step. Never move an already published tag. Give subsequent changes a new version.

## 5. Make the release public

Review the draft under Releases and download its two attached files to a new folder. Run shasum -a 256 -c X360-Studio-0.8.0-rc2.zip.sha256 in that folder. Confirm the archive matches the one you tested. Check the complete repository history and Actions logs for private data.

When ready, open the repository Settings → General → Danger Zone → Change repository visibility. Choose Public and review GitHub's confirmation. This exposes the repository and its history. Open Releases, edit the draft, keep Set as a pre-release selected, and publish. Check the release link while signed out. Share the repository and release links. Invite testers to use the compatibility issue template. Never attach game files, IPAs or personal logs.

[Draft releases](https://cli.github.com/manual/gh_release_create) · [GitHub releases](https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository) · [Repository visibility](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/managing-repository-settings/setting-repository-visibility).
