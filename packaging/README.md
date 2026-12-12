# Lexa packages: how to cut a release

For whoever maintains Lexa. From this (private) repo:

1. `scripts/release.sh X.Y.Z`: writes `VERSION`, moves the `[Unreleased]` part of `CHANGELOG.md` to `[X.Y.Z] - date`
   and runs the cheap checks (`bash -n`, `py_compile`, `packaging/test-armar.sh`). It refuses if the version does not go
   up or if `[Unreleased]` is empty.
2. Read the changelog, then commit only those two files: `git commit -m "Lexa Agent X.Y.Z" -- VERSION CHANGELOG.md`.
3. `scripts/release.sh X.Y.Z /path/to/lexa-agent-public`: exports `HEAD` with `git archive` (work that is not committed
   here is never published), commits it to the public clone as "Vurix Research <contact@vurix.site>" and prints the push
   command. It does not push.
4. Push: `git -C /path/to/lexa-agent-public push origin main`. CI (`ci.yml`) runs on that push. When it is green,
   `publicar.yml` builds `lexa.deb`, `lexa.rpm` and the pacman package, signs the repositories and `lexa.tar.gz`,
   publishes gh-pages, and creates the release `vX.Y.Z` (`lexa.deb`, `lexa.rpm`, `lexa.tar.gz`, `lexa.tar.gz.asc`, `instalar.sh`).

A few minutes later users get the new version through their system updater or the app's update button.

## How the publish workflow decides

- It runs only after CI finished green on a push to `main` (`workflow_run`), or by hand (`workflow_dispatch`).
- The `version` job skips everything if the release `vX.Y.Z` already exists. The same version number never gets
  different packages, which is what made apt say "hash sum mismatch". A commit without a new `VERSION` publishes nothing.
- Actions are pinned by commit SHA. pytest is pinned in `ci.yml`.

## How the update check trusts a download

- The app reads `VERSION` from `main` on GitHub, then downloads `releases/latest/download/lexa.tar.gz` and
  `lexa.tar.gz.asc`, and installs only if the signature is from `62B776C648B78D4FD892C2A25B6505C18F40D566`. The public key
  it checks against is `lexa-firma.asc`: `/usr/share/lexa/lexa-firma.asc` in the package, or `packaging/lexa-firma.asc` of
  the installed copy in `~/.local/share/lexa/fuente`.
- If the release has not caught up with the announced `VERSION` yet, the app says "still being published, try later".
- Limit: installs from before this change (1.7.2 and older) still update from `main.tar.gz` with no signature until
  they are reinstalled from the new packages.

## Good to know

- Fixed links: `https://github.com/vurix-research/lexa-agent-public/releases/latest/download/lexa.deb`, `.../lexa.rpm`, `.../lexa.tar.gz` and its `.asc`.
- The workflow needs the secret `LEXA_GPG_PRIVADA` (a private key without a passphrase, the one matching `lexa-firma.asc`, fingerprint `62B776C648B78D4FD892C2A25B6505C18F40D566`) and GitHub Pages publishing the `gh-pages` branch.
- To test without building packages: `packaging/test-armar.sh` (or `packaging/armar.sh --solo-arbol /tmp/x`). Building them for real needs `dpkg-deb` and `rpmbuild`: `packaging/armar.sh`.
- The package's menu entry is called `flow-lexa.desktop`, the same name `install.sh` creates in `~/.local/share/applications`. With Lexa already installed you don't get two "Lexa" icons.
- `lexa-iniciar` installs Lexa the first time it runs, without downloading Lexa from the internet. If the package carries a newer version, the app offers the update (it reads the local package, no internet) and installs it with its button.
- Fedora and openSUSE: the .rpm imports its key when installed (`%posttrans`, deferred with systemd-run). Without that, PackageKit and Discover silently skip new versions.
- Private key backup: keep it outside the repo (offline backup) and as the `LEXA_GPG_PRIVADA` secret on GitHub, never in any repo. If it is lost you have to create a new one, and users would have to reinstall the package.
- To test in a VM: build the packages and repositories inside an Ubuntu, Mint or Fedora VM and serve them over local HTTP.
