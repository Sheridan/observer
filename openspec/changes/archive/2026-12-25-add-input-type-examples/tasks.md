# Tasks

Source of the port (read-only reference): `/home/sheridan/development/home-it`
— `roles/observer/templates/etc/observer/config.yaml.j2`,
`group_vars/all/all.yaml` (`observer_journald`), `group_vars/gentoo.yaml`
(`observer_logfile`), `host_vars/gate/observer.yaml`
(`observer_journald_extra`), `host_vars/ai/observer.yaml`
(`observer_logfile_extra`), and `roles/observer/templates/etc/observer/templates/`.

## 1. journald-rules example

- [x] 1.1 Create `examples/journald-rules/example_config.yaml`: a static
  self-contained config (no Jinja) with `debug`, `session_storage`
  (`./storage`), `formatter` (`./templates`), `output.telegram` (token pool
  `tokens:` with placeholders `AAAAA:BBBBB` / `CCCCC:DDDDD`, one `Observers`
  target with room `-12345677890`), `input.grafana` listener (`::1:3214`),
  and `input.journald` with the 33 rules: the 17 generic rules from
  `group_vars/all/all.yaml` (sshd×10, `systemd_service_start_stop`,
  `oom_killed`, `storage_error`, `new_session`, `llm_model_loaded`,
  `llm_model_ready`, `llm_unit_failed`), `interface_status` as a static
  interface alternation (design D4), and the 15 gateway rules from
  `host_vars/gate/observer.yaml` (`dhcpd`×4, `fail2ban_ban`, `pppd`×2 —
  `pppd_wan_up`, `pppd_wan_down` — `certbot`×3,
  `provider_watchdog`×5). Regexes written as single-quoted YAML scalars
  with single backslashes (halve the deployment's doubled backslashes, keep
  `''` for literal apostrophes); Russian rationale comments distilled into
  short English comments (design D2, D6); every rule carries
  `outputs: [Observers]`. Verify: `python -c "import yaml;
  yaml.safe_load(open('examples/journald-rules/example_config.yaml'))"`
  parses; the rule list contains exactly the 33 names above.
- [x] 1.2 Port the 33 telegram templates into
  `examples/journald-rules/templates/telegram/<rule>.j2` (one per journald
  rule name, stems matching rule names 1:1), plus self-contained
  `templates/default.j2` (copy of the packaged default,
  `packaging/gentoo/app-admin/observer/files/templates/default.j2`) and
  `templates/default_footer.j2` (the deployment's 🕰 timestamp + 💻 host
  version from `roles/observer/templates/etc/observer/templates/`, design
  D3). Verify: 33 template files exist, each stem matches a journald rule
  name, and every template ends with `{% include "default_footer" %}`.
- [x] 1.3 Add documentation links to the new example: a reference to
  `examples/journald-rules/` in `doc/input-journald.md` (rules cookbook)
  and `doc/input-grafana.md` (listener configuration), English prose,
  relative links matching the existing doc style. Verify: both files
  contain a working relative link to `../examples/journald-rules/`.

## 2. logfile-rules example

- [x] 2.1 Create `examples/logfile-rules/example_config.yaml`: static
  self-contained config with `session_storage` (`./storage`), `formatter`
  (`./templates`), `output.telegram` (single placeholder `token:
  'AAAAA:BBBBB'`, one `Observers` target with room `-12345677890`), and
  `input.logfile` with the 9 rules: the 7 emerge rules from
  `group_vars/gentoo.yaml` (`emerge_download_start`,
  `emerge_download_done`, `emerge_rsync_start`, `emerge_start`,
  `emerge_done`, `emerge_failed`, `emerge_sync_error` — paths
  `/var/log/emerge-fetch.log` and `/var/log/emerge.log`, identifier
  `portage`) and the 2 strata rules from `host_vars/ai/observer.yaml`
  (`strata_loaded`, `strata_ready` — identifier `strata/<model>`, path
  under `/var/lib/strata/<model>/`). Same regex and comment conventions as
  task 1.1; add an English comment that these rules read
  `portage:portage`-owned logs (mode 660), so the observer user needs group
  access (the Ansible-side `observer_extra_groups` concern, design D6).
  Verify: the config parses with `yaml.safe_load`; the rule list contains
  exactly the 9 names above.
- [x] 2.2 Port the 9 telegram templates into
  `examples/logfile-rules/templates/telegram/<rule>.j2` (stems matching
  rule names 1:1), plus self-contained `templates/default.j2` (packaged
  copy) and `templates/default_footer.j2` (deployment 🕰/💻 version, design
  D3). Verify: 9 template files exist, each stem matches a logfile rule
  name, every template ends with `{% include "default_footer" %}`.
- [x] 2.3 Add documentation links to the new example: extend the example
  reference in `doc/input-logfile.md` with `examples/logfile-rules/`
  (rules cookbook alongside the existing basic storage reference).
  Verify: the file contains a working relative link to
  `../examples/logfile-rules/`.

## 3. Cross-example verification

- [x] 3.1 Run the bidirectional pairing and regex-compile checks (design
  D7) over both examples: every rule `name` has a `telegram/<name>.j2`
  template and every template has a rule, across both example configs;
  every ported `positive`/`negative` pattern compiles under `re`. Verify:
  the check reports 42 rules paired with 42 templates, zero orphans in
  either direction, zero compile errors.
- [x] 3.2 Track the examples' storage directories (design D8): add
  `examples/basic/storage/.gitkeep`, `examples/journald-rules/storage/.gitkeep`,
  and `examples/logfile-rules/storage/.gitkeep`, plus a `.gitignore`
  negation `!examples/*/storage/.gitkeep` under the `examples/*/storage/*`
  rule, so a fresh clone carries the storage folder the logfile input
  persists read positions into. Verify: `git check-ignore` reports no match
  for each `.gitkeep` while still matching a regular file under
  `examples/*/storage/`; `git status --short` lists the three `.gitkeep`
  files as new.
- [x] 3.3 Startup smoke per the telegram-multi-bot-batching precedent: run
  each example config briefly in the project environment with the working
  directory set to the example directory — the config's relative paths
  (`./storage`, `./templates`) resolve against the CWD:
  `cd examples/<example> && PYTHONPATH=<root>/src <root>/trash/.venv/bin/python -m observer example_config.yaml`.
  Expected and harmless: liveness-delivery retries failing against the
  placeholder tokens, and a port conflict if 3214 is already served.
  Verify: both runs start without configuration, template, regex, or
  storage errors and stay alive for several seconds; terminate the
  processes afterwards.

## 4. Shared documentation and final check

- [x] 4.1 Update `README.md` and `doc/development.md`: keep
  `examples/basic/` as the onboarding starting point and add a pointer to
  `examples/journald-rules/` and `examples/logfile-rules/` for
  copy-paste-ready rule fragments and their paired templates. Verify: both
  files mention the two new examples with working relative links.
- [x] 4.2 Update `doc/index.md` and `doc/configuration.md`: extend the
  examples mentions (the runnable worked example line in index.md, the
  complete-example sections in configuration.md) to list all three
  examples. Verify: both files list `journald-rules` and `logfile-rules`
  with working relative links.
- [x] 4.3 Update `doc/templates.md` (mention the full rule↔template paired
  sets in the new examples next to the basic chain walkthrough) and
  `doc/output-telegram.md` (point the token-pool pattern at
  `examples/journald-rules/`, whose config demonstrates `tokens:`).
  Verify: both files contain the new mentions with working relative links.
- [x] 4.4 Expand the worked example in `doc/input-journald.md` into a full
  chain (design D9): source journal line → rule regex → named captures as
  event fields → message template → rendered delivery message. Complete the
  existing `new_session` example with its template and rendered message, and
  add a second example built from `examples/journald-rules/` (`fail2ban_ban`:
  rule, `telegram/fail2ban_ban.j2`, sample line, rendered message). Produce
  every rendered-message block by rendering the real example templates
  through the formatter stack (fallback loader, StrictUndefined, autoescape
  off, `_all_` dump) with a representative event context — never by hand.
  Verify: the doc shows the full chain for both examples, and each rendered
  block equals the real render output.
- [x] 4.5 Expand the worked example in `doc/input-logfile.md` into a full
  chain (design D9) the same way as task 4.4: complete the existing `test`
  rule example (its message renders through the global default template —
  the fallback chain at work) and add a cookbook example from
  `examples/logfile-rules/` (`emerge_done`: rule, template, sample line,
  rendered message). Rendered blocks produced through the formatter stack,
  never by hand. Verify: the doc shows the full chain for both examples,
  and each rendered block equals the real render output.
- [x] 4.6 Integration check: `openspec validate add-input-type-examples`
  passes; re-run the task 3.1 pairing/compile check clean; `git status`
  shows only the intended new example files, the `.gitignore` negation, the
  three `.gitkeep` files, and the doc edits; confirm no packaging change is
  needed (the ebuild's `dodoc -r doc examples` ships the new directories
  automatically). Verify: validate output clean, pairing check 42/42,
  working tree matches the intended change scope.

## Workflow follow-up

- Archive the change after review is satisfied; the lifecycle
  git-commit-push action commits and pushes the archived result.