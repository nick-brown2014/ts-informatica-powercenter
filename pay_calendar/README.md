# Pay Calendar

Oracle-native replacement for the Informatica PowerCenter workflow
`wf_Pay_Calendar` (still kept, for reference, in `XML/Pay_Calendar`).

The process marks exactly one row of `PAY_PERIOD` as the current pay period
(`CURR_PP_FLAG = 'Y'`), verifies the result and emails the recipient list.

* `pay_calendar.sql` — PL/SQL package `PAY_CALENDAR` holding all data logic.
* `run_pay_calendar.py` — thin runner: connection, transaction, parameters, email.
* `requirements.txt` — `oracledb` (python-oracledb).

## Install

```sh
sqlplus user/password@db @pay_calendar.sql
pip install -r requirements.txt
```

## Environment variables

| Variable | Required | Description |
| --- | --- | --- |
| `PAY_CALENDAR_DB_USER` | yes | Oracle user owning/able to update `PAY_PERIOD` |
| `PAY_CALENDAR_DB_PASSWORD` | yes | Oracle password |
| `PAY_CALENDAR_DB_DSN` | yes | Oracle DSN, e.g. `host:1521/service_name` |
| `PAY_CALENDAR_EMAIL_LIST` | yes | Comma separated recipients (replaces `$$WF_PAY_CALENDAR_EMAIL_LIST`) |
| `PAY_CALENDAR_EMAIL_FROM` | yes | From address |
| `PAY_CALENDAR_SMTP_HOST` | yes | SMTP relay host |
| `PAY_CALENDAR_SMTP_PORT` | no | SMTP port, default `25` |
| `PAY_CALENDAR_ENV` | no | Environment label used in the subject, default `Prod` (was derived from `$PMRepositoryServiceName`) |

## Run

```sh
# Current period determined from the system date
python run_pay_calendar.py

# Explicit period, equivalent to setting $$PP_NUM / $$PP_END_YEAR in the parameter file
python run_pay_calendar.py --pp-num 17 --pp-end-year 2019
```

`--pp-num` and `--pp-end-year` default to `None`. Both must be supplied and
must match an existing `PAY_PERIOD` row, otherwise the process falls back to the
system-date rule — the same behaviour as the original router on
`lkp_Existing_Pay_Period`.

Reset, set and verify run in a single transaction. A failed verification rolls
the transaction back and exits non-zero (replacing the workflow ABORT/SUSPEND),
and any failure sends the `Error Setting Pay Period` mail that `on_failure_mail`
used to send. Progress is logged to stdout.

## Mapping to the original workflow

| PowerCenter session / mapping | Replacement | Statement |
| --- | --- | --- |
| `s_Pay_Calendar_Reset_Pay_Calendar` / `m_Pay_Calendar_Reset_Pay_Calendar` | `pay_calendar.reset_current` | `UPDATE PAY_PERIOD SET CURR_PP_FLAG = NULL WHERE CURR_PP_FLAG = 'Y'` |
| `s_Pay_Calendar_Set_Pay_Calendar` / `m_Pay_Calendar_Set_Pay_Calendar` (`lkp_Existing_Pay_Period`, parameter path) | `pay_calendar.set_current` | `UPDATE PAY_PERIOD SET CURR_PP_FLAG = 'Y' WHERE PP_NUM = :p_pp_num AND PP_END_YEAR = :p_pp_end_year` |
| `s_Pay_Calendar_Set_Pay_Calendar` / `m_Pay_Calendar_Set_Pay_Calendar` (`lkp_New_Current_Pay_Period`, system-date path) | `pay_calendar.set_current` | `UPDATE PAY_PERIOD SET CURR_PP_FLAG = 'Y' WHERE PP_START_DTE <= TRUNC(SYSDATE) AND PP_END_DTE >= TRUNC(SYSDATE)` |
| `s_Pay_Calendar_Verify_Pay_Calendar` / `m_Pay_Calendar_Verify_Pay_Calendar` (`lkp_Current_Pay_Period`, `exp_Check_Current_Flag` ABORTs) | `pay_calendar.verify_current` | `SELECT COUNT(*) FROM PAY_PERIOD WHERE CURR_PP_FLAG = 'Y'`, then `RAISE_APPLICATION_ERROR(-20001, 'There is no pay period set.')` / `RAISE_APPLICATION_ERROR(-20002, 'There are more than one pay periods set to current.')` |
| `s_Pay_Calendar_Build_Message` / `m_Pay_Calendar_Build_Message` (`exp_Initial` subject/message) | `pay_calendar.get_current` + `build_message` in the runner | `SELECT PP_NUM, PP_END_YEAR, PP_START_DTE, PP_END_DTE, PAY_DTE FROM PAY_PERIOD WHERE CURR_PP_FLAG = 'Y'` |
| `Email_Pay_Calendar` task | `send_email` in the runner (`smtplib`) | — |
| `on_failure_mail` (`Error Setting Pay Period`) | failure branch of `main` in the runner | — |

The original set step used `TRUNC(SESSSTARTTIME)`; the SQL uses
`TRUNC(SYSDATE)`. The verify step ran against a flat-file target and the build
step wrote `PAY_PERIOD_MESSAGE_FILE`; neither intermediate file is needed now.
