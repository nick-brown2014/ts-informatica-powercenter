# `wf_Pay_Calendar` local ELT replacement

This directory provides an Oracle-native SQL transform with a thin Python 3
runner. It updates `HISTDBA.PAY_PERIOD` and does not reproduce the
PowerCenter flat-file message targets.

## PowerCenter mapping

* `s_Pay_Calendar_Reset_Pay_Calendar`: `sql/reset_current.sql`.
* `s_Pay_Calendar_Set_Pay_Calendar`: `sql/select_target.sql` (numeric,
  existing override), `sql/select_by_date.sql` (fallback), and
  `sql/set_current.sql`.
* `s_Pay_Calendar_Verify_Pay_Calendar`: `sql/verify_current.sql`; the runner
  requires exactly one `CURR_PP_FLAG = 'Y'` row.
* `s_Pay_Calendar_Build_Message`: `format_message` in `runner.py`.
* `Email_Pay_Calendar`: injected `Notifier`; the default
  `StdoutNotifier` is intentionally a no-op transport that prints the
  notification. The legacy KSH flow uses `mailx`. A real SMTP/SES/Resend
  adapter may be added at this seam, but no credentials or provider are wired
  here.

The reset and set are deliberately one transaction, unlike the original
four-session sequence. Verification runs before commit; no matching period or
any other failure rolls back both reset and set, preventing a visible
zero-current-row window and preserving the previous state on failure.

The Router semantics are preserved: numeric parameters are converted like
PowerCenter, but a matching `(PP_NUM, PP_END_YEAR)` row must exist for the
parameter branch to win. Numeric-but-missing, empty, and non-numeric values
use the run-date branch. Date boundaries are inclusive.

## Run-date semantics

The XML's `exp_Set_Date` expression is `TRUNC(SESSSTARTTIME)`, so the
PowerCenter run-date lookup also uses the session start date at midnight.
This implementation explicitly normalizes a supplied `datetime` as-of value
to its calendar date before binding it. The final day of a period is therefore
included, matching the PowerCenter expression and avoiding driver-dependent
timestamp behavior. If production `PP_END_DTE` values contain a non-midnight
time component, the normalized midnight comparison still includes that
calendar day; this does not introduce a difference from PowerCenter's
truncated session timestamp.

## Configuration and running

Connection configuration comes only from environment variables:

* `DB_USER`
* `DB_PASSWORD`
* `DB_DSN` (for example, `host:1521/service`)

Optional CLI inputs are `--pp-num`, `--pp-end-year`, `--as-of YYYY-MM-DD`,
`--environment`, and `--recipients email1@example.com,email2@example.com`.
`PAY_CALENDAR_ENVIRONMENT` and `WF_PAY_CALENDAR_EMAIL_LIST` provide defaults
for the last two options. For example:

```sh
DB_USER=HISTDBA DB_PASSWORD='...' DB_DSN='host:1521/FREEPDB1' \
  python3 pay_calendar/runner.py --as-of 2024-05-01 --environment Dev_repo
```

## Local Oracle test

Docker must be available and have `gvenzl/oracle-free:slim` pulled. The
following single command creates a venv, starts the local Oracle Free
container, creates `HISTDBA.PAY_PERIOD`, seeds 26 invented 14-day periods,
runs the complete test suite, and removes the container afterward:

```sh
pay_calendar/scripts/test_local.sh
```

The test cases cover date selection, existing and missing overrides,
non-numeric/empty parameters, zero and multiple starting current rows,
rollback on an out-of-range date, and byte-for-byte subject/body formatting
for single- and double-digit periods under every environment-prefix case.

## Limits of local verification

Synthetic local data cannot establish parity with real production data, real
`ORA_BIIS` connectivity or `HISTDBA` grants, the actual notification transport,
or the external scheduler that currently triggers the ONDEMAND workflow.
