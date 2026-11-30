# Paper controls runbook

- **Kill switch:** create the file at the configured `kill_switch_path` (for example `STOP`). Decisions are denied while it exists. Remove it to allow decisions again. Removing it does not clear a halt.
- **Halt state:** shown by `HaltStore.active()`. Automatic halts are set by the daily loss limit and the consecutive failure limit.
- **Reset a halt:** only by a named operator: `HaltStore.reset("<name>")`. Reset is never automatic.
- **Audit log:** JSON Lines, one decision per line with `ts`, `cycle_id`, `allowed`, `rule`, `reason`, `inputs`. Read with any JSON tool.
- **Rule meanings:** KILL_SWITCH, HALTED, DAILY_LOSS_UNKNOWN, DAILY_LOSS_LIMIT, FAILURE_COUNT_UNKNOWN, CONSECUTIVE_FAILURES, CAPITAL_UNKNOWN, PROFIT_UNKNOWN, CYCLE_LOSS_LIMIT, ALLOWED.
- **Invalid config:** startup fails with `ControlConfigError`. Fix the value; defaults are not substituted.
