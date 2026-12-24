# Proposal

## Why

The `observer` launcher installed at `/usr/bin/observer` kills the service
with exit code 127 on every start:
`/usr/lib/python-exec/python3.14/observer: this Python implementation
(python3.14) is not supported by the script.` — observed on spc during the
home-it `observer-ebuild-migration` verification. The launcher's shebang
makes the kernel run `python3.14 /usr/bin/observer`, and Python prepends
the script's directory (`/usr/bin`) to `sys.path[0]`. `/usr/bin` carries
python-exec2 multi-call wrapper scripts shipped by other packages —
including `/usr/bin/bottle.py` from `dev-python/bottle` — so observer's
`import bottle` (the grafana listener) resolves to the wrapper instead of
the site-packages module; the wrapper, executed under observer's `argv[0]`,
concludes the implementation is unsupported and exits 127, taking the
service down. The previous git-clone deployment ran the script from
`/opt/observer` and never hit this; the ebuild's `/usr/bin` placement does.
Verified on spc by hand: the launcher runs cleanly under `python3.14 -P`,
and the failing import chain reproduces without it.

## What Changes

- Add the `-P` (safe path) option to the generated launcher's shebang in
  `observer-9999.ebuild`: `#!/usr/bin/${EPYTHON} -P`, with a comment
  explaining the shadowing. With `-P` (Python ≥ 3.11) the script's
  directory stays out of `sys.path`, so every observer import resolves
  from site-packages and no `/usr/bin` wrapper can shadow it. Launcher
  location, unit, dependencies, and everything else stay unchanged.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `gentoo-packaging`: modify "Live package fetched from the repository" —
  the launcher SHALL run with the script's directory excluded from the
  import path, so python-exec2 wrappers carried in `/usr/bin` by other
  packages cannot shadow the site-packages imports; add the scenario
  covering a system that carries such wrappers.

## Impact

- `packaging/gentoo/app-admin/observer/observer-9999.ebuild`: one-line
  shebang change in the generated launcher, plus comment.
- `doc/packaging.md`: the launcher bullet notes the `-P` (safe path)
  shebang flag and why it is needed.
- Downstream: the babylon_5 import picks up the fix; the observer service
  starts on spc/gate/ai after re-merge, completing the home-it
  `observer-ebuild-migration` verification.
- Unit file, dependencies, configuration, templates: untouched.
