# Pay Calendar (Oracle + Python replacement for `wf_Pay_Calendar`)

Oracle-native reimplementation of the PowerCenter workflow `wf_Pay_Calendar`
(`XML/Pay_Calendar`). The workflow marks exactly one `PAY_PERIOD` row as the current
pay period and emails the result; this directory does the same with plain SQL plus a
thin Python runner, with no PowerCenter dependency.

## Layout

```
pay_calendar/
  run_pay_calendar.py   runner (step ordering, abort conditions, email)
  requirements.txt      oracledb
  sql/                  one file per workflow step, bind variables only
```

## Configuration

All settings come from environment variables. Optionally pass `--config <file>`
(or set `PAY_CALENDAR_CONFIG`) pointing at an INI file with a `[pay_calendar]`
section using the same key names; environment variables take precedence.

| Variable | Required | Replaces | Notes |
| --- | --- | --- | --- |
| `ORACLE_DSN` | yes | `INFO_TARGET` connection | e.g. `dbhost:1521/BIIS` |
| `ORACLE_USER` | yes | `INFO_TARGET` connection | schema owning `PAY_PERIOD` |
| `ORACLE_PASSWORD` | yes | `INFO_TARGET` connection | |
| `SMTP_HOST` | yes | Informatica SMTP config | |
| `SMTP_PORT` | no | | defaults to `25` |
| `MAIL_FROM` | no | | defaults to `pay_calendar@localhost` |
| `PAY_CALENDAR_EMAIL_LIST` | yes | `$$WF_PAY_CALENDAR_EMAIL_LIST` | comma- or semicolon-separated |
| `PP_NUM` | no | `$$PP_NUM` in `/data/BIISINT/control/BIIS_parms.iparms` | |
| `PP_END_YEAR` | no | `$$PP_END_YEAR` in the same parameter file | |
| `PAY_CALENDAR_ENV_PREFIX` | no | `v_ENVIRONMENT` from `$PMRepositoryServiceName` | e.g. `Dev: `, `Test: `, `Prod: ` |

`PP_NUM` and `PP_END_YEAR` are used only when both are present and parse as numbers
(mirroring the `IS_NUMBER()` / `TO_DECIMAL()` checks in `exp_Initial`); otherwise the
run date path is used.

## Running

```bash
python3 -m pip install -r pay_calendar/requirements.txt
python3 pay_calendar/run_pay_calendar.py            # date path
PP_NUM=07 PP_END_YEAR=2019 python3 pay_calendar/run_pay_calendar.py   # parameter path
```

Steps run in the workflow's order and each one must succeed before the next starts,
matching the `WORKFLOWLINK` conditions (`Status = Succeeded`):

1. reset current flag
2. set current flag (parameter path or run-date path)
3. verify exactly one current row
4. build the message and email it

The transaction is committed only after step 3 succeeds. Any failure rolls back,
sends the corresponding failure email (`Error Resetting Pay Period`,
`Error Setting Pay Period`, `Error Verifying Pay Period`) and exits non-zero.

Verify logic mirrors `exp_Check_Current_Flag`:

| `COUNT_CURRENT` | Behaviour |
| --- | --- |
| `1` | continue to build message |
| `0` or NULL | abort with `!!!! There is no pay period set.` |
| `> 1` | abort with `!!!! There are more than one pay periods set to current.` |

Success email (from `exp_Initial` of `m_Pay_Calendar_Build_Message`):

```
Subject: <ENV>Pay Calendar Process Completed Successfully for: <PP_END_YEAR>-<v_PP_NUM>

Current Pay Period = <v_PP_NUM>
Begin Date         = <PP_START_DTE MM/DD/YYYY>
End Date           = <PP_END_DTE MM/DD/YYYY>
```

`v_PP_NUM` is zero-padded to width 2 when `PP_NUM < 10`, otherwise the plain number.

## Parity mapping

| PowerCenter session | Mapping | New artifact |
| --- | --- | --- |
| `s_Pay_Calendar_Reset_Pay_Calendar` | `m_Pay_Calendar_Reset_Pay_Calendar` (`SQ_PAY_PERIOD_RESET` filter `CURR_PP_FLAG = 'Y'`, `exp_Initial` → NULL, `upd_Reset_Current_PP`) | `sql/01_reset_current.sql` |
| `s_Pay_Calendar_Set_Pay_Calendar` (PARAMETERS_EXIST branch) | `m_Pay_Calendar_Set_Pay_Calendar` (`lkp_Existing_Pay_Period`, `exp_Set_Current_Pay_Period_Param`, `upd_Set_Current_PP_Param`) | `sql/02_set_current_by_param.sql` |
| `s_Pay_Calendar_Set_Pay_Calendar` (PARAMETERS_NOT_EXIST branch) | `m_Pay_Calendar_Set_Pay_Calendar` (`exp_Set_Date` `TRUNC(SESSSTARTTIME)`, `lkp_New_Current_Pay_Period`, `exp_Set_Current_Pay_Period_Non_Param`, `upd_Set_Current_PP_Non_Param`) | `sql/02_set_current_by_date.sql` |
| `s_Pay_Calendar_Verify_Pay_Calendar` | `m_Pay_Calendar_Verify_Pay_Calendar` (`lkp_Current_Pay_Period` SQL override, `exp_Check_Current_Flag` ABORTs) | `sql/03_verify_current.sql` + `verify_current()` |
| `s_Pay_Calendar_Build_Message` | `m_Pay_Calendar_Build_Message` (`SQ_PAY_PERIOD` filter `CURR_PP_FLAG = 'Y'`, `exp_Initial` subject/message) | `sql/04_build_message.sql` + `build_message()` |
| `Email_Pay_Calendar` task | — | `send_mail()` |
| `on_failure_mail` tasks | — | `send_failure_mail()` |
| `INFO_TARGET` connection | — | `ORACLE_DSN` / `ORACLE_USER` / `ORACLE_PASSWORD` |
| `BIIS_parms.iparms` (`$$PP_NUM`, `$$PP_END_YEAR`) | — | `PP_NUM` / `PP_END_YEAR` |

### Known differences

- The verify mapping wrote its message to the flat file `PAY_PERIOD_VERIFY_FILE`; the
  runner logs it instead.
- Build message wrote `SUBJECT`/`MESSAGE` to `PAY_PERIOD_MESSAGE_FILE` before the email
  task read the workflow variables; the runner passes them directly to the email.
- The original failure emails attached the session log (`%g`); the runner includes the
  error text instead.
