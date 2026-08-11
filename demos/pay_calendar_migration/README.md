# Pay Calendar migration demo

A runnable Python port of the Informatica PowerCenter workflow `wf_Pay_Calendar`,
driven by parsing the repository export in [`XML/Pay_Calendar`](../../XML/Pay_Calendar)
(`POWERMART/REPOSITORY/FOLDER[@NAME="Pay_Calendar"]`).

Nothing is hard-coded from the workflow: the table DDL, source filters, lookup
SQL, router group conditions, output file names and task order are all read from
the XML at runtime with `xml.etree.ElementTree`. The Oracle `PAY_PERIOD` table is
replaced by an in-memory SQLite table seeded with a sample biweekly pay calendar,
and the Email task prints the composed message instead of sending it.

## Running it

Python 3.10+, no third-party packages.

```bash
cd demos/pay_calendar_migration

# system-date branch: SESSSTARTTIME decides the current pay period
python3 run_demo.py

# parameter branch: equivalent to $$WF_PP_END_YEAR / $$WF_PP_NUM in the parameter file
python3 run_demo.py --pp-end-year 2026 --pp-num 3

# read the parameters from an Informatica-style parameter file
python3 run_demo.py --parameter-file BIIS_parms.iparms.sample

# also dump the metadata the parser extracted from the export
python3 run_demo.py --show-metadata
```

Each run executes Reset -> Set -> Verify -> Build Message -> Email, writes the two
flat files under `output/` (stand-in for `$PMTargetFileDir`) and prints the email
that the `Email_Pay_Calendar` task would have sent:

```
[Email] Email_Pay_Calendar -- when $s_Pay_Calendar_Build_Message.Status = Succeeded
  To: biis-operators@example.gov
  Subject: Pay Calendar Process Completed Successfully for: 2026-17
  Current Pay Period = 17
  Begin Date         = 08/09/2026
  End Date           = 08/22/2026
```

Useful flags: `--xml` (another export), `--output-dir` (`$PMTargetFileDir`),
`--repository-service-name` (`$PMRepositoryServiceName`, drives the `Dev: `/`Test: `/
`Prod: ` subject prefix; the export's repository is `Prd_Repo_Srvc`, which matches
none of the `DECODE` branches, so the prefix is empty unless overridden),
`--email-list` (`$$WF_PAY_CALENDAR_EMAIL_LIST`).

## Files

| File | Role |
| --- | --- |
| `powercenter_parser.py` | Parses SOURCE/TARGET/MAPPING/WORKFLOW metadata into dataclasses |
| `pipeline.py` | SQLite `PAY_PERIOD` stand-in, the four migrated mappings, and the workflow runner |
| `run_demo.py` | CLI: parameter handling, metadata dump, workflow execution |
| `BIIS_parms.iparms.sample` | Sample of the workflow's parameter file |
| `output/` | Generated flat files (git-ignored) |

## PowerCenter object -> Python component

### Sources and targets

| PowerCenter | Migrated to |
| --- | --- |
| `SOURCE PAY_PERIOD` (Oracle `HISTDBA`, `ORA_BIIS`) | `pipeline.sample_pay_periods()` seed rows |
| `TARGET PAY_PERIOD` (Oracle) | `pipeline.open_database()` — `CREATE TABLE` generated from the `TARGETFIELD` list, `number(p,s)`/`varchar2`/`date` mapped to SQLite types, `PP_NUM`+`PP_END_YEAR` as primary key |
| `TARGET PAY_PERIOD_VERIFY_FILE` (flat file) | `output/pay_period_verify_file.txt` (name from the session's `SESSIONEXTENSION` "Output filename") |
| `TARGET PAY_PERIOD_MESSAGE_FILE` (flat file) | `output/pay_period_message_file.txt` |

### Workflow

| PowerCenter | Migrated to |
| --- | --- |
| `WORKFLOW wf_Pay_Calendar` | `pipeline.run_workflow()` |
| `TASKINSTANCE` + `WORKFLOWLINK` (`FROMTASK`/`TOTASK`) | `Workflow.execution_order()` — topological sort of the link graph from `Start` |
| `CONDITION="$<task>.Status = Succeeded"` | `pipeline._condition_met()`, checked against the recorded status of each finished task |
| `$$WF_SUBJECT`, `$$WF_MESSAGE`, `$$WF_PP_END_YEAR`, `$$WF_PP_NUM`, `$$WF_PAY_CALENDAR_EMAIL_LIST` | fields on `pipeline.RunContext` |
| Pre/post-session variable assignment (`VALUEPAIR`, e.g. `$$MAP_SUBJECT` <-> `$$WF_SUBJECT`) | direct writes to `RunContext.wf_subject` / `wf_message` in `run_build_message()` |
| `Parameter Filename=/data/BIISINT/control/BIIS_parms.iparms` | `run_demo.read_parameter_file()` / `--pp-end-year`, `--pp-num` |
| `TASK Email_Pay_Calendar` (type `Email`) | `pipeline.run_email_task()` — resolves the `$$WF_*` attributes and prints them |
| `SESSSTARTTIME` | `RunContext.session_start_time` |
| `ABORT('...')` in expressions | `pipeline.SessionAborted`, which fails the session and stops the workflow |

### Mappings

**`m_Pay_Calendar_Reset_Pay_Calendar`** -> `run_reset_pay_calendar()`

| Transformation | Migrated to |
| --- | --- |
| `SQ_PAY_PERIOD_RESET` (Source Filter `PAY_PERIOD.CURR_PP_FLAG = 'Y'`) | `SELECT ... WHERE <source filter read from the XML>` |
| `exp_Initial.o_CURR_PP_FLAG = NULL` | `SET CURR_PP_FLAG = NULL` |
| `upd_Reset_Current_PP` (`DD_UPDATE`) | `UPDATE` keyed on `PP_NUM`/`PP_END_YEAR` |

**`m_Pay_Calendar_Set_Pay_Calendar`** -> `run_set_pay_calendar()`

| Transformation | Migrated to |
| --- | --- |
| `exp_Initial.v_PARAM_PP_NUM/v_PARAM_PP_END_YEAR` (`IIF(NOT IS_NUMBER($$PP_NUM), 0, TO_DECIMAL(...))`) | `_is_number()` guard, defaulting to `0` |
| `lkp_Existing_Pay_Period` (condition `PP_NUM = in_PARAM_PP_NUM AND PP_END_YEAR = in_PARAM_PP_END_YEAR`) | lookup query on the seeded table |
| `exp_Determine_Parameters_Exist.o_PARAM_EXISTS_FLAG` (`IIF(NOT ISNULL(lkp_PP_NUM), TRUE, FALSE)`) | `param_exists_flag` |
| `rtr_Parameter_Non_Parameter` groups `PARAMETERS_EXIST` / `PARAMETERS_NOT_EXIST` | branch selection; the group expressions are read from the XML and logged |
| `exp_Set_Date.o_CURRENT_DATE` (`TRUNC(SESSSTARTTIME)`) | `session_start_time.date()` |
| `lkp_New_Current_Pay_Period` (condition `PP_START_DTE <= in_CURRENT_DATE AND PP_END_DTE >= in_CURRENT_DATE`) | date-range query |
| `exp_Set_Current_Pay_Period_{Param,Non_Param}.o_CURR_PP_FLAG = 'Y'` and both `upd_Set_Current_PP_*` (`DD_UPDATE`) | single `UPDATE ... SET CURR_PP_FLAG = 'Y'` on the selected key |

**`m_Pay_Calendar_Verify_Pay_Calendar`** -> `run_verify_pay_calendar()`

| Transformation | Migrated to |
| --- | --- |
| `lkp_Current_Pay_Period` (Lookup SQL Override `SELECT COUNT(*) ... WHERE CURR_PP_FLAG = 'Y'`) | the override SQL is executed verbatim against SQLite |
| `exp_Check_Current_Flag.o_CURRENT_FLAG_SET` (`DECODE`/`ABORT`) | count `== 1` writes `!!!! Current flag has been properly set`; `0` and `> 1` raise `SessionAborted` with the original abort text |
| `PAY_PERIOD_VERIFY_FILE.SUBJECT` | verify flat file |

Note: `SQ_PAY_PERIOD`/`exp_Initial`/`lkp_Current_Pay_Period` exist in this mapping
only to drive one row through the lookup (`o_MIN_PP_NUM = 1`), so the migrated step
runs the count query directly.

**`m_Pay_Calendar_Build_Message`** -> `run_build_message()`

| Transformation | Migrated to |
| --- | --- |
| `SQ_PAY_PERIOD` (Source Filter `PAY_PERIOD.CURR_PP_FLAG = 'Y'`) | current-row query using the filter from the XML |
| `exp_Initial.v_PP_NUM` (`IIF(PP_NUM < 10, LPAD(..., 2, '0'), ...)`) | `_pad_pp_num()` |
| `exp_Initial.v_ENVIRONMENT` (`DECODE(SUBSTR($PMRepositoryServiceName, 1, 4), ...)`) | `_environment_prefix()` |
| `exp_Initial.v_SUBJECT` / `SETVARIABLE($$MAP_SUBJECT, ...)` | `RunContext.wf_subject` |
| `exp_Initial.v_MESSAGE` (`... || CHR(10) || ...`, dates via `TO_CHAR(..., 'MM/DD/YYYY')`) | `RunContext.wf_message`, `_to_char_date()` |
| `exp_Final` -> `PAY_PERIOD_MESSAGE_FILE.SUBJECT/MESSAGE` | message flat file |

## Known simplifications

- Flat files are written as `FIELD: value` lines rather than the export's
  fixed-width (`DELIMITED="NO"`) layout, so the multi-line `MESSAGE` stays readable.
- Update Strategy transformations become plain `UPDATE` statements; partitioning,
  caching, tracing levels, commit intervals and session logs are ignored.
- Failure email tasks (`on_failure_mail`) are not simulated; an aborted session
  prints its abort message and exits non-zero.
- Oracle `DATE` columns are stored as ISO-8601 text, which keeps SQLite's string
  comparisons chronological for the date-range lookup.
