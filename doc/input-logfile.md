# Logfile input

The logfile input watches plain log files tail-style: each rule owns one
file, new lines are matched against the rule, and matches become events
delivered to the rule's outputs. Rule keys and defaults are documented in
[configuration.md](configuration.md); matching semantics in
[rule-matching.md](rule-matching.md).

## Per-rule file watching

The input runs in a background thread that watches each logfile rule's
configured `path`, checking for new content approximately once per second.
Lines appended to a watched file are processed on a subsequent poll without
restarting the system. Each rule matches its own file: a file's lines are
tested only against the rule that owns it.

## Read position persistence

The read position of each rule is persisted in session storage — the
`input_logfile.yaml` file under the configured `session_storage.storage_folder`
(see [configuration.md](configuration.md)) — and saved after every poll
cycle. After a restart, reading resumes from the stored position, so
already processed lines are not emitted again.

When no read position is stored for a rule — the first watch of a file —
the input starts reading at the **end** of the file, ignoring content that
already exists: only lines appended after the first poll are processed.

## Truncated files

When a watched file is smaller than its stored read position — it was
truncated or replaced — the system reports the truncation and resumes
reading at the end of the file.

## Event content

Each new non-empty line is matched against its rule. When the rule
matches, the emitted event carries:

- the full line (`full_message`);
- the rule's configured `identifier`, or `"unset"` when the rule defines
  none;
- the named capture groups of the matching rule, plus the rule's `name`
  as `rule_name` (see [rule-matching.md](rule-matching.md)).

The event is routed to the outputs configured on the rule.

## Worked example

With the `test` rule from [configuration.md](configuration.md):

```yaml
input:
  logfile:
    rules:
    - name: test
      identifier: sometest
      match:
        positive: '^.*test (?P<one>.+?) (?P<two>.+?) test.*$'
        negative: 'foo'
      path: /var/log/test.log
      outputs:
      - Observers
```

Appending this line to `/var/log/test.log`:

```
Dec 24 12:00:00 myhost test hello world test done
```

The next poll reads it; the positive pattern matches — capturing `one`
`hello` and `two` `world` — and the negative pattern `foo` appears nowhere
in the line, so the rule matches. The emitted event carries:

```yaml
rule_name: test
one: hello
two: world
full_message: Dec 24 12:00:00 myhost test hello world test done
identifier: sometest
timestamp: 2026-12-24 12:00:00   # the time the line was read
host: myhost
input_plugin_name: logfile
```

A line such as `test bar baz test foo` matches the positive pattern but is
rejected by the negative one — no event is produced for it.

After every poll cycle the read positions are stored in
`<storage_folder>/input_logfile.yaml`:

```yaml
positions:
  test: 50
```

The stored value is the byte offset in the file where the next poll
resumes. The bundled example ships a stored-positions file:
[`examples/basic/storage/input_logfile.yaml`](../examples/basic/storage/input_logfile.yaml).

## Error resilience

When a watched file cannot be opened or read — it is temporarily
unavailable, for example — the system reports the read error and continues
polling subsequent cycles. The report names the file and the underlying
error, for example:

```
Could not open/read file /var/log/test.log: [Errno 2] No such file or directory: '/var/log/test.log'
```

A truncated file is reported the same way (`Log file /var/log/test.log
truncated`) and polling continues from the end of the file. A broken file
never stops the input or the other rules.
