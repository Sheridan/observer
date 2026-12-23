# Tasks

## 1. Token configuration and rotation

- [x] 1.1 Normalize `tokens`/`token` in `OutputTelegram.check_options`: accept a `tokens` list, keep single `token` as a one-entry list, prefer `tokens` when both present, and fail startup with a clear message when neither is set; cover with unit tests in `tests/unit/test_telegram.py` (list config, single-token config, both present, neither present)
- [x] 1.2 Implement round-robin token selection (in-memory cursor advancing per Bot API call, starting at the first token after restart) and make `_query` use the selected token; verify with unit tests asserting consecutive calls rotate tokens and that a fresh plugin starts at token zero

## 2. Buffered asynchronous delivery

- [x] 2.1 Implement the per-target buffer: `send_message` enqueues the rendered message and returns without any HTTP call; verify with a unit test that enqueuing performs no Bot API request
- [x] 2.2 Add the dispatcher thread with the flush tick: every `flush_interval` (default 40, configurable) merge each non-empty buffer with the separator (default `➿`, configurable) joined as `\n<separator>\n` in arrival order and send it once per room; skip empty buffers; verify with unit tests for merge content, custom separator, custom interval, and empty-buffer skip
- [x] 2.3 Keep the startup liveness message immediate: send it through the rotation path without waiting for a flush; verify with a unit test that the liveness request is issued during `OutputRouter` construction

## 3. Failure handling and pending retry

- [x] 3.1 Implement per-bot retry on failure: on transport error or non-200, try the next token, each token exactly once per attempt, stopping when all tokens fail; verify with unit tests (second bot succeeds; all bots fail once each with no repeat of the same token)
- [x] 3.2 Implement the pending queue: fully failed batches are stored with `deadline = now + retry_timeout` (default 30, configurable) and retried on later ticks indefinitely in oldest-first order, using the same rotation; nothing is persisted across restarts; verify with unit tests (retry after timeout, no retry before it, all-fail keeps the batch pending)
- [x] 3.3 Confirm non-fatal behavior end to end: reported failures never propagate into the router's delivery loop or kill the dispatcher thread; verify with a unit test where every Bot API call raises and subsequent messages are still buffered and flushed

## 4. Integration, docs, and config examples

- [x] 4.1 Extend the integration test stub (`tests/integration/conftest.py`) to serve multiple bot tokens and record per-token requests; add an integration scenario where two buffered messages are merged and delivered alternately across tokens
- [x] 4.2 Update `config.yaml` comments and `examples/basic/example_config.yaml` with `tokens`, `flush_interval`, `retry_timeout`, and `separator` (comments only, no real secrets); verify examples still parse by running the example config against the test stub
- [x] 4.3 Update project documentation in `doc/` describing the telegram output options and the new delivery semantics (batching latency, non-guaranteed batch order, no persistence across restarts); verify the documented example config matches `examples/basic/example_config.yaml`

## Workflow follow-up

- Run the full test suite (`make test` or the project's standard command) and `openspec validate telegram-multi-bot-batching` before review.
- Archive the change after implementation is merged.