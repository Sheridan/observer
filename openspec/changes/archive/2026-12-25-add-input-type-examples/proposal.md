# Proposal

## Why

The only bundled example, `examples/basic/`, is a minimal onboarding
configuration: a single bot token, two journald rules, one logfile rule, and
four templates. Real deployments run far richer configurations — the
operator's home infrastructure carries 42 rule-and-template pairs across the
journald and logfile inputs, a pool of bot tokens, and a Grafana listener.
Users who want copy-paste-ready configuration fragments for common log
sources (sshd, systemd services, OOM kills, emerge logs, and so on) have
nothing to copy from. This change ports the full rule and template set from
that real deployment into two self-contained examples organized by input
type, with all secrets replaced by placeholders.

## What Changes

- Add `examples/journald-rules/` — a self-contained example holding a full
  configuration with 33 journald rules (17 generic: sshd×10, systemd service
  start/stop, OOM kill, storage error, new session, LLM model loaded/ready
  and unit failure; 1 `interface_status` with a static interface
  alternation; 15 host-specific: dhcpd×4, fail2ban, pppd×2, certbot×3,
  provider-watchdog×5), the 33 paired telegram templates, a telegram output
  with a bot token pool (placeholders), and the optional grafana listener
  input.
- Add `examples/logfile-rules/` — a self-contained example holding a
  configuration with 9 logfile rules (7 emerge/portage rules carrying
  `path` and `identifier`, 2 strata file-based liveness markers), the 9
  paired telegram templates, a storage example, and a single-token telegram
  output.
- Port all 42 templates from the deployment, each kept in a 1:1 pair with
  its rule: the rule `name` matches the template file stem under
  `templates/telegram/`, which is how the formatter's fallback chain
  resolves them. Every rule and template ships in the example of its input
  type.
- Convert the ported regexes from the deployment's convention (double
  backslashes, because the deployment's Jinja template embeds the values
  into double-quoted YAML) into static single-quoted YAML scalars with
  single backslashes; translate the Russian rationale comments into concise
  English comments per the language policy.
- Update the documentation cross-links: `README.md` and the doc files that
  reference examples, plus new references to the two examples from
  `doc/input-journald.md`, `doc/input-logfile.md`, `doc/input-grafana.md`,
  `doc/templates.md`, `doc/configuration.md`, and `doc/index.md`.
- Track the examples' storage directories: `storage/.gitkeep` in all three
  examples plus a `.gitignore` negation, so every example is runnable from
  a fresh clone — the logfile input persists read positions every poll
  cycle and session storage does not create missing folders.
- Expand the worked examples in `doc/input-journald.md` and
  `doc/input-logfile.md` into full chains — source line, rule regex,
  captured event fields, message template, rendered delivery message —
  rendered through the real formatter stack, keeping the existing examples
  and adding one cookbook-based example per input (`fail2ban_ban`,
  `emerge_done`).
- Verify that both example configurations parse and start against the test
  stub, following the precedent of the telegram-multi-bot-batching change.

No packaging change is needed: the live ebuild installs the whole
`examples/` directory as package documentation (`dodoc -r doc examples`).

## Capabilities

### New Capabilities

None — this change adds configuration examples and documentation links
only; no spec-level behavior changes. The change opts out of specs via
`skip_specs: true` in `.openspec.yaml`.

### Modified Capabilities

None.

## Impact

- `examples/journald-rules/` and `examples/logfile-rules/` (new directories:
  config, templates, storage).
- `.gitignore`: negation pattern keeping the three `storage/.gitkeep` files
  tracked.
- `README.md` and `doc/` cross-links updated to reference the new examples.
- No changes to `src/observer`, tests, or `packaging/gentoo`.
- Package documentation grows: the ebuild's `dodoc -r doc examples` ships
  the new examples to installed systems.