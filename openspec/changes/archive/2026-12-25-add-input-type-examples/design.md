# Design

## Context

See proposal.md — Why. The repository currently ships one example,
`examples/basic/`: a minimal config (`example_config.yaml`), four templates
(`default.j2`, `default_header.j2`, `default_footer.j2`,
`telegram/new_session.j2`), and a gitignored `storage/`. The layout rule in
`openspec/config.yaml` requires every example to be a self-contained
`examples/<example>/` directory holding its own config, templates, and
storage.

The source of the port is the operator's Ansible deployment (`home-it`):
a `config.yaml.j2` that renders the observer config from group/host vars,
42 rules (17 generic journald + 1 generated `interface_status` + 15
gateway journald extras + 7 emerge logfile + 2 strata logfile), and 42
telegram templates — one per rule, each ending with
`{% include "default_footer" %}`. Verified facts shaping the design:

- The formatter resolves a rule named `X` through
  `telegram/X.j2 → X.j2 → telegram/default.j2 → default.j2`
  (`src/observer/formatter/template_loader.py`).
- Every deployment template includes only `default_footer` — none includes
  `default_header`.
- The deployment stores regexes with doubled backslashes (`\\S`) because
  the Jinja template embeds values into double-quoted YAML; the rendered
  config single-unescapes them.
- No secrets appear in the ported sources: host vars carry paths and
  regexes only; tokens and chat ids come from an Ansible vault.
- The ebuild installs examples wholesale: `dodoc -r doc examples`.

## Goals / Non-Goals

**Goals:**

- Two self-contained examples, `examples/journald-rules/` and
  `examples/logfile-rules/`, that users can copy rule fragments and paired
  templates from directly.
- A strict 1:1 rule ↔ template pairing across both examples (42 rules, 42
  templates, zero orphans in either direction).
- Placeholder-only secrets; every example config parses, starts, and every
  ported regex compiles.
- Examples runnable from a fresh clone (tracked storage folders), and doc
  worked examples showing the full line → regex → template → message chain,
  rendered through the real formatter stack.

**Non-Goals:**

- No changes to `src/observer`, specs, tests, or packaging (the ebuild
  picks the new examples up automatically).
- No porting of Ansible-side concerns: package manifests, user groups,
  service management, vault wiring — only the observer config fragments
  they influence get a comment.
- `examples/basic/` stays untouched as the onboarding entry point.

## Decisions

### D1. Split by input type, not by host or as one example

`journald-rules/` (33 rules) and `logfile-rules/` (9 rules). Users search
by where their logs live, which also matches the doc set
(`input-journald`, `input-logfile`) and the spec layout. Rejected
alternatives: one big `production/` example (an unrunnable mix of hosts,
one huge config) and per-host examples (`gateway/`, `llm-host/` — would
duplicate generic rules across directories or force fragment-only configs).
The grafana listener rides along in `journald-rules/` (mirroring the
gateway deployment where it coexists with journald rules); a 4-line block
does not deserve its own directory.

### D2. Static configs, single-quoted YAML scalars

Example configs are static YAML — no Jinja, no generation. Regexes are
written as single-quoted YAML scalars with single backslashes (`\S`, `\d`,
`\s`, `\.`, `\w`), halving the deployment's doubled backslashes; literal
apostrophes keep the `''` convention inside single quotes (the
`new_session` rule). Single quotes matter: in double-quoted YAML, `\S` is
an invalid escape and would break parsing.

### D3. Pairing invariant: rule `name` ↔ `templates/telegram/<name>.j2`

Every ported rule ships the template with the matching stem, so no rule
depends on the formatter's `default` fallback. Each example directory
carries its own self-contained copies of the shared defaults:
`default.j2` (safety-net fallback) and `default_footer.j2` (included by
all 42 rule templates). The footer uses the deployment's style
(🕰 timestamp + 💻 host) rather than basic's minimal ▶◀, since the ported
templates are written against it.

### D4. `interface_status` becomes a static alternation

The deployment generates the interface alternation from Ansible network
vars. The example hardcodes a plausible alternation (e.g.
`enp5s0|wlan0`) with a comment to replace the names with the host's real
interfaces — the pattern is the teachable part, not the names.

### D5. Placeholders for every secret-shaped value

Token pool in `journald-rules/` (`tokens:` with `AAAAA:BBBBB`,
`CCCCC:DDDDD`), single `token:` in `logfile-rules/`, chat room
`-12345677890` — the same placeholder style as `examples/basic/`. Vault
values never appear in the repository.

### D6. Comments: distilled English rationale, not translation

Language policy requires English prose. The deployment's Russian comments
carry real rationale (anchor on `NOTICE` to skip `INFO` noise, skip
per-request telemetry, `pon:` duplication, start-limit backstops); each
becomes a short English comment on the rule. Mechanical full translation
is rejected — example configs stay readable. Logfile rules that read
`portage:portage`-owned logs get a comment that the observer user needs
group access (the Ansible-side `observer_extra_groups` concern).

### D7. Verification follows the established precedent

The telegram-multi-bot-batching change verified examples by parsing the
config and running it against the test stub. Same here, plus two checks
this change specifically needs: (a) a bidirectional pairing check — every
rule name has a template and every template has a rule, across both
examples; (b) every ported regex compiles under `re` (case-sensitive, as
the runtime matcher is). Both checks run as task steps; no permanent test
is added (non-goal).

### D8. Track the storage directories with `.gitkeep`

The logfile input saves read positions every poll cycle, and
`SessionStorage.store()` opens the storage file without creating the parent
directory. `examples/*/storage/*` is gitignored and git does not track empty
directories, so on a fresh clone no example has a storage folder and the
logfile thread dies on its first save — the startup smoke caught this in
`logfile-rules`; `basic` survives only because its folder physically exists
on this machine. Track `storage/.gitkeep` in all three examples with a
`.gitignore` negation `!examples/*/storage/.gitkeep`: examples become
self-contained and runnable as the layout rule requires, with zero src
behavior change, keeping the `skip_specs` opt-out. Rejected alternatives:
`os.makedirs` in `SessionStorage.store()` — the proper product fix that
would also help users pointing `storage_folder` at a new directory, but a
behavior change requiring a `session-storage` spec delta; deferred to a
separate change. A «create the folder before running» comment — leaves the
examples broken out of the box.

### D9. Worked examples show full chains, rendered for real

Each input doc carries the complete chain in one place: source line → rule
regex → named captures as event fields → message template → rendered
delivery message. The existing examples (`new_session` in
`doc/input-journald.md`, `test` in `doc/input-logfile.md`) are completed to
that shape, and each input doc gains one cookbook example from the new
examples (`fail2ban_ban`, `emerge_done`). Rendered-message blocks are
produced by rendering the real example templates through the formatter
stack — fallback loader, StrictUndefined, autoescape off, the `_all_`
dump — with a representative event context, never written by hand, so the
docs cannot drift from runtime behavior. `doc/templates.md` stays the
mechanics page (fallback chain, rendering context) and cross-links the
chains.

## Risks / Trade-offs

- [Ported regexes may not match other machines' log formats] → they are
  documented patterns with rationale comments, not guarantees; users adapt
  names and anchors — that is the copy-paste use case.
- [Example configs could drift from the deployment they mirror] → they
  are a dated snapshot; the port happens once, no sync mechanism is
  introduced (non-goal).
- [Doubled → single backslash conversion errors] → D7's compile check
  catches every malformed regex before commit.
- [Examples bind port 3214 like basic does] → accepted; example configs
  are starting points, users change the listen port before running
  alongside a real instance (basic already carries this property).
- [Gitignore negation subtleties] → the parent `examples/*/storage/`
  directory is not itself excluded (only its contents match
  `examples/*/storage/*`), so `!examples/*/storage/.gitkeep` re-includes
  the file; task 3.2 verifies with `git check-ignore`.