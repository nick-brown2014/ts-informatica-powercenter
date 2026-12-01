# wf_COMPTIME

Oracle package and Python entry point for `wf_COMPTIME`. The source of truth is
[`XML/COMPTIME`](../XML/COMPTIME), which is unchanged.

## Deploy and run

Use Oracle 12.2 or later and Python 3.10 or later. Install in the schema owning
`COMP_TIME_DAILY_TBL` and `COUNTER_TBL` (verify the legacy `INFO_TARGET` connection
mapping) and grant it direct `SELECT` on `HISTDBA.PAY_PERIOD` if it does not already
own the table. The runtime account in this setup is the installing schema. If
using a separate runtime account, configure object resolution plus `INSERT` on
`COMPTIME_FEED_STAGE` and `EXECUTE` on `COMPTIME_ETL`. The migration does not create
or modify the three existing business tables.

From this directory and an authenticated SQL*Plus session in the installing
schema:

```sql
@comptime_stage.sql
@comptime.sql
```

Install the staging table once. Re-run only `@comptime.sql` for package updates.
The transaction-local staging rows are cleared on commit or rollback. The
runner sets the Oracle numeric characters to `.,` and calendar to Gregorian
before reading dates or numbers.

Set these variables before calling the runner:

| Variable | Purpose |
| --- | --- |
| `COMPTIME_ORACLE_DSN` | Oracle connect descriptor / Easy Connect DSN. |
| `COMPTIME_ORACLE_USER` | Oracle login for the workflow. |
| `COMPTIME_ORACLE_PASSWORD` | Oracle credential provided through the runtime secret store. |
| `COMPTIME_ROOT_DIR` | Legacy `$Param_Root_Directory`: contains `data/int/in/COMPTIME` and `data/archive/COMPTIME`. |
| `COMPTIME_FILENAME` | Legacy `$Param_COMPTIME_filename`: the input basename, not a path. |
| `COMPTIME_REPOSITORY_SERVICE` | Legacy `$PMRepositoryServiceName` for the subject prefix (`Dev_`, `Test`, `Prod`); other prefixes are omitted. |
| `COMPTIME_EMAIL_LIST` | Comma-separated addresses from `$$WF_COMPTIME_EMAIL_LIST`. |
| `COMPTIME_EMAIL_FROM` | Sender address accepted by the relay. |
| `COMPTIME_SMTP_HOST` | Trusted internal SMTP relay accepting unauthenticated SMTP. |
| `COMPTIME_SMTP_PORT` | Relay port (optional; default `25`). |

```sh
python3 -m pip install -r requirements.txt
python3 run_comptime.py
```

Schedule one run at a time (export lines 624–625, 1034–1035). Publish a complete
feed atomically before starting the job, and do not replace it while the job is
running. Input and archive paths must be on the same filesystem, and the archive
directory must already exist. The feed contains SSNs; restrict permissions on
both locations. Do not rerun blindly: the targets are insert-only and an archive
or mail warning occurs **after** commit. Investigate the persisted rows and source
file before recovering an archive or rerunning a feed.

## Session mapping

| PowerCenter step | Implementation and XML references |
| --- | --- |
| Start → `s_COMPTIME_Current_Pay_Period` / `m_COMPTIME_Current_Pay_Period` | `current_pay_period` selects `HISTDBA.PAY_PERIOD` where `CURR_PP_FLAG = 'Y'` and returns year, number and zero-padded year-period (29–37, 517–526, 539–544, 659–662, 959). |
| `s_COMPTIME_Load_COMP_TIME_DAILY_TBL` / `m_COMPTIME_Load_COMP_TIME_DAILY_TBL` | Stages the twelve-column U0287D01 CSV. `load_daily` selects numeric SSNs without converting the stored SSN, uses the resolved current period (`Y` lookup), converts valid `YYYYMMDD` dates and inserts the mapped fields without truncating or replacing target rows (6–27, 59–75, 313–314, 349–350, 387–397, 415, 428–442, 900–921, 936, 961). |
| `s_COMPTIME_Build_Message_Counters` / `m_COMPTIME_Build_Message_Counters` | `build_counters` counts staged numeric SSNs (`D`), inserts one `COUNTER_TBL` row with counter-step start time, mapping name and exact description, and returns the count. The three unconnected target fields are not explicitly inserted. Uses the same resolved `Y` period to format email (41–49, 90–95, 103–116, 126–140, 182–183, 231–234, 252–254, 789–794, 841, 960). |
| Counters post-session success command | After commit, attempt the move to `data/archive/COMPTIME/u0827d01_P<YYYYPP>.txt` before sending mail. Both source readers refer to the same filename and directory (757–762, 817–828, 900–911); never move after the daily load alone. |
| `email_COMPTIME_Complete` | Send the mapped subject and body (including the two spaces before the period and the tab before `= `) after the archive attempt. The timestamp is only stored in Oracle, not formatted into the email. Archive and email errors warn without invalidating successful data work. There is no exported failure email (90–95, 628–631, 757–762, 772–779, 954–962). |

## Parity decisions

- **Single snapshot and transaction.** Both PowerCenter readers open the same
  direct-input path. This runner stages the source once and uses those same
  records for the two Oracle procedures. One transaction covers both inserts
  and count verification. That replaces the per-session target commits (10,000
  rows and EOF, no rollback-on-errors; lines 841–845, 936–940). Bad CSV/encoding,
  bad numeric detail columns or Oracle errors fail the whole database phase.
  There are no PowerCenter reject files (605, 795–796, 922–923).
- **Data validation.** Python only decodes Windows-1252 CSV (double quotes,
  comma, no skipped rows; 7, 750, 862) and passes raw text and record width.
  Oracle requires 12 fields on qualifying detail rows; nonnumeric header/trailer
  rows are ignored. Numeric means a signed/unsigned dot-decimal or exponent
  representable as an Oracle number; there is no additional SSN digit-only
  validation. Oracle uses the target precision and scale; empty fields or `*`
  become NULL, and invalid `YYYYMMDD` dates become NULL rather than changing
  which records qualify. Confirm numeric edge cases and invalid-date behavior
  against a representative PowerCenter run before cutover.
- **Pay period and count.** Require exactly one flagged row and reuse it for the
  entire run. The export's first session sets separate variables with `MAX`
  aggregation and the two later lookups permit `Use Any Value` (182–183, 349–350,
  577–579); this runner rejects zero or multiple current rows rather than
  selecting an ambiguous period. It also rejects an empty detail set or a count
  different from the daily insert count, without archiving or emailing.
- **File and mail side effects.** The archive filename intentionally spells
  `u0827d01` (761), even though the source definition is `U0287D01` (6). The
  rename is atomic on the same filesystem and replaces an existing archive
  name, like a same-filesystem `mv`; a failed rename still permits completion
  mail. Configure operational alerts for these warnings. The legacy MS1252
  fixed-width `comp_time_date_file.txt` and Latin1 fixed-width
  `comptime_message_file.txt` are not emitted: their values are carried in
  memory, and `No Merge` was configured for both `.out` names (50–58, 76–82,
  643, 674–691, 723, 798–815). Check for external consumers and arrange a
  compatibility publisher before cutover if needed.

## Verification

```sh
python3 -m py_compile run_comptime.py test_run_comptime.py
python3 -m unittest discover -v
```

The synthetic tests exercise the actual CSV parser and archive filesystem I/O,
with Oracle and SMTP calls mocked. No Oracle DSN or SMTP relay was provided.
Before enabling any live run, compile in a development schema and verify the
typed daily rows, date/null conversion, counter column population, rollback on
missing/duplicate current period or invalid input, archive permissions, and
delivery through a test relay.
