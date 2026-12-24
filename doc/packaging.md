# Gentoo packaging

`packaging/gentoo/` is a portage overlay that installs and runs observer on
Gentoo: a live ebuild fetched from the project's git repository, runtime
dependencies declared as portage packages, a dedicated service user and
group, a systemd unit, and a minimal system configuration free of secrets.

## Overlay layout

```
packaging/gentoo/
├── acct-group/observer/      # the observer group
├── acct-user/observer/       # the observer service user
├── app-admin/observer/
│   ├── observer-9999.ebuild  # the live ebuild
│   ├── metadata.xml          # maintainer and upstream metadata
│   └── files/
│       ├── config.yaml       # minimal system configuration
│       ├── observer.service  # the systemd unit
│       └── templates/        # the bundled Jinja2 templates
├── metadata/layout.conf      # masters = gentoo
└── profiles/repo_name        # repository name: observer
```

To use it, make the directory available to portage and register it in
`/etc/portage/repos.conf` (or a file under `/etc/portage/repos.conf/`) with
`observer` as the repository name; packages are then emerged as usual:

```bash
emerge app-admin/observer
```

## Live ebuild

`app-admin/observer-9999.ebuild` is a live ebuild (version 9999): portage
fetches observer's source directly from the project's git repository
(`EGIT_REPO_URI`) rather than a release archive, built for Python 3.14.
Installation places:

- the observer module into the interpreter's site directory;
- an executable `/usr/bin/observer` launcher that mirrors
  `python -m observer` under the selected interpreter. Its shebang
  carries `-P` (safe path), keeping the script directory (`/usr/bin`)
  out of `sys.path` so python-exec2 wrapper scripts carried there by
  other packages — `bottle.py` from `dev-python/bottle`, for example —
  cannot shadow the site-packages imports;
- the README and the `doc/` documentation set — including this document —
  plus the bundled `examples/`, as package documentation under
  `/usr/share/doc/observer-9999/`.

`src_test` runs the unit-test layer (`pytest tests/unit`) with `PYTHONPATH`
pointing at the source tree, but portage skips the whole test phase unless
the `test` USE flag is enabled for the package
(`RESTRICT="!test? ( test )"`). The `systemd` USE flag gates the systemd
integration; both flags are off by default. See USE flags below.

## USE flags

Both integrations are opt-in. To enable them for a single merge:

```bash
USE="test systemd" emerge app-admin/observer
```

To enable them permanently, add a package USE entry:

```
# /etc/portage/package.use/observer
app-admin/observer test systemd
```

With `test`, the merge runs the unit test suite and pulls in pytest; with
`systemd`, it installs the systemd unit and the journal bindings.

## Dependencies

Every runtime dependency of observer is declared as a portage package, so
emerging the package installs them before observer runs: Python 3.14,
`dev-python/jinja2`, `dev-python/bottle`, `dev-python/requests`,
`dev-python/pyyaml`, and `acct-user/observer`. The journal bindings the
journald input needs, `dev-python/python-systemd`, are a runtime dependency
only when the `systemd` USE flag is enabled.

Test-only dependencies stay out of runtime and are gated as well: pytest is
pulled in as a build dependency only when the `test` USE flag is enabled,
powers `src_test` only, and is never pulled in for the running service.

## Dedicated user and group

Installation provides a dedicated system user and group `observer` with
dynamically allocated ids:

- the user owns its writable state directory `/var/lib/observer`;
- the user is a member of `systemd-journal`, the group required to read
  the system journal;
- the user has a non-login shell — it cannot be used interactively.

The ebuild keeps `/var/lib/observer/storage` — the session storage the
service writes read positions into — owned by the user across upgrades.

## Systemd unit

The systemd integration is opt-in: the unit and the journal bindings
(`dev-python/python-systemd`) are installed only when the `systemd` USE flag
is enabled for the package. Without the flag no unit is installed, and the
journald input reports the missing bindings at runtime — the rest of observer
works as usual.

`files/observer.service` starts observer as the dedicated service user with
the system configuration file:

```ini
ExecStart=/usr/bin/observer /etc/observer/config.yaml
```

The unit runs after the network is up and uses `Restart=on-failure`, so the
service recovers automatically when the process exits abnormally. Enable
it with `systemctl enable --now observer`.

## System configuration

The package installs a minimal configuration at
`/etc/observer/config.yaml` (together with the templates under
`/etc/observer/templates/`) that contains **placeholder credentials
instead of real secrets** and absolute paths for state and templates. The
development configuration at the repository root — the one holding real
tokens — is never part of the package. The file is installed group-readable
only (`0640`, group `observer`), because it will hold the real bot token.

`/etc` is CONFIG_PROTECTED: when the package is upgraded or reinstalled
over an existing installation whose `/etc/observer/config.yaml` was
modified, portage reports the modification instead of silently replacing
it, and the administrator-modified configuration remains in place. After
replacing the placeholder token with the real one, edit the file directly —
your edits survive upgrades.

## License

The package declares `GPL-3`, matching the `LICENSE` file at the repository
root.
