"""Executable Python port of the PowerCenter workflow ``wf_Pay_Calendar``.

Every step is derived from the metadata parsed out of ``XML/Pay_Calendar``: the
``PAY_PERIOD`` table is created from the Oracle TARGET definition, the source
filters and lookup conditions come from the mapping TABLEATTRIBUTEs, the flat
file names come from the SESSIONEXTENSION writer attributes, and the step order
comes from the WORKFLOWLINK graph.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

from powercenter_parser import Folder, Workflow

PAY_PERIOD_TABLE = "PAY_PERIOD"
VERIFY_TARGET = "PAY_PERIOD_VERIFY_FILE"
MESSAGE_TARGET = "PAY_PERIOD_MESSAGE_FILE"

# Oracle datatypes of the TARGET definition mapped onto SQLite storage classes.
SQLITE_TYPES = {"number(p,s)": "INTEGER", "varchar2": "TEXT", "date": "TEXT"}


class SessionAborted(Exception):
    """Raised where a PowerCenter expression calls ABORT() and fails the session."""


@dataclass
class RunContext:
    """Holds the workflow variables ($$WF_*) shared between sessions and tasks."""

    session_start_time: datetime
    repository_service_name: str
    output_dir: Path
    wf_pp_end_year: str = ""
    wf_pp_num: str = ""
    wf_subject: str = ""
    wf_message: str = ""
    wf_email_list: str = ""
    log: list[str] = field(default_factory=list)

    def emit(self, message: str) -> None:
        self.log.append(message)
        print(message)


def open_database(folder: Folder, seed_rows: list[dict[str, object]]) -> sqlite3.Connection:
    """Create the in-memory stand-in for the Oracle ``PAY_PERIOD`` table and seed it."""
    columns = folder.targets[PAY_PERIOD_TABLE]
    primary_key = [f.name for f in columns if f.keytype == "PRIMARY KEY"]
    definitions = []
    for column in columns:
        sql_type = SQLITE_TYPES.get(column.datatype, "TEXT")
        null_clause = " NOT NULL" if column.nullable == "NOTNULL" else ""
        definitions.append(f"{column.name} {sql_type}{null_clause}")
    definitions.append(f"PRIMARY KEY ({', '.join(primary_key)})")

    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.execute(f"CREATE TABLE {PAY_PERIOD_TABLE} (\n  " + ",\n  ".join(definitions) + "\n)")

    names = [column.name for column in columns]
    placeholders = ", ".join(f":{name}" for name in names)
    connection.executemany(
        f"INSERT INTO {PAY_PERIOD_TABLE} ({', '.join(names)}) VALUES ({placeholders})",
        [{name: row.get(name) for name in names} for row in seed_rows],
    )
    connection.commit()
    return connection


def sample_pay_periods(reference: date, periods: int = 26) -> list[dict[str, object]]:
    """Build a biweekly pay calendar for the year of ``reference``.

    The first period starts on the Sunday on or before January 1st, matching the
    biweekly federal pay calendar the original workflow operates on. The first
    period is seeded as current so the Reset step has a row to clear.
    """
    first_day = date(reference.year, 1, 1)
    start = first_day - timedelta(days=(first_day.weekday() + 1) % 7)
    rows: list[dict[str, object]] = []
    for index in range(periods):
        period_start = start + timedelta(days=14 * index)
        period_end = period_start + timedelta(days=13)
        rows.append(
            {
                "PP_NUM": index + 1,
                "PP_END_YEAR": period_end.year,
                "PP_START_DTE": period_start.isoformat(),
                "PP_END_DTE": period_end.isoformat(),
                "LV_NUM": index + 1,
                "LV_YEAR": period_end.year,
                "PAY_DTE": (period_end + timedelta(days=7)).isoformat(),
                "CURR_PP_FLAG": "Y" if index == 0 else None,
            }
        )
    return rows


def _pad_pp_num(pp_num: int) -> str:
    """exp_Initial.v_PP_NUM: IIF(PP_NUM < 10, LPAD(TO_CHAR(PP_NUM), 2, '0'), TO_CHAR(PP_NUM))."""
    return f"{pp_num:02d}" if pp_num < 10 else str(pp_num)


def _environment_prefix(repository_service_name: str) -> str:
    """exp_Initial.v_ENVIRONMENT: DECODE(SUBSTR($PMRepositoryServiceName, 1, 4), ...)."""
    return {"Dev_": "Dev: ", "Test": "Test: ", "Prod": "Prod: "}.get(
        repository_service_name[:4], ""
    )


def _to_char_date(value: str) -> str:
    """TO_CHAR(<date>, 'MM/DD/YYYY')."""
    return date.fromisoformat(value).strftime("%m/%d/%Y")


def _is_number(value: str) -> bool:
    """IS_NUMBER(<string>)."""
    try:
        float(value)
    except (TypeError, ValueError):
        return False
    return True


def _to_decimal(value: str) -> float:
    """IIF(NOT IS_NUMBER(<string>), 0, TO_DECIMAL(<string>))."""
    return float(value) if _is_number(value) else 0.0


def _write_flat_file(folder: Folder, target: str, path: Path, rows: list[dict[str, str]]) -> None:
    """Write a flat file TARGET using the field order of its TARGETFIELD list."""
    names = [column.name for column in folder.targets[target]]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="latin-1") as handle:
        for row in rows:
            for name in names:
                handle.write(f"{name}: {row.get(name, '')}\n")


def run_reset_pay_calendar(
    folder: Folder, connection: sqlite3.Connection, context: RunContext
) -> None:
    """m_Pay_Calendar_Reset_Pay_Calendar.

    SQ_PAY_PERIOD_RESET reads PAY_PERIOD.CURR_PP_FLAG = 'Y', exp_Initial sets
    o_CURR_PP_FLAG to NULL, and upd_Reset_Current_PP flags the row DD_UPDATE.
    """
    mapping = folder.mappings["m_Pay_Calendar_Reset_Pay_Calendar"]
    source_filter = mapping.transformation("SQ_PAY_PERIOD_RESET").attributes["Source Filter"]
    rows = connection.execute(
        f"SELECT PP_NUM, PP_END_YEAR FROM {PAY_PERIOD_TABLE} WHERE {source_filter}"
    ).fetchall()
    for row in rows:
        connection.execute(
            f"UPDATE {PAY_PERIOD_TABLE} SET CURR_PP_FLAG = NULL"
            " WHERE PP_NUM = ? AND PP_END_YEAR = ?",
            (row["PP_NUM"], row["PP_END_YEAR"]),
        )
        context.emit(
            f"  reset current flag on pay period {row['PP_END_YEAR']}-{_pad_pp_num(row['PP_NUM'])}"
        )
    connection.commit()
    context.emit(f"  rows updated: {len(rows)}")


def run_set_pay_calendar(
    folder: Folder, connection: sqlite3.Connection, context: RunContext
) -> None:
    """m_Pay_Calendar_Set_Pay_Calendar.

    exp_Initial converts $$PP_END_YEAR / $$PP_NUM (assigned from the workflow
    variables $$WF_PP_END_YEAR / $$WF_PP_NUM) with IS_NUMBER, lkp_Existing_Pay_Period
    checks the parameters against PAY_PERIOD, exp_Determine_Parameters_Exist sets
    PARAM_EXISTS_FLAG, and rtr_Parameter_Non_Parameter routes to either the
    parameter branch or the system-date branch (exp_Set_Date + lkp_New_Current_Pay_Period).
    Both branches end in an update setting CURR_PP_FLAG = 'Y'.
    """
    mapping = folder.mappings["m_Pay_Calendar_Set_Pay_Calendar"]
    router = mapping.transformation("rtr_Parameter_Non_Parameter")

    param_pp_end_year = _to_decimal(context.wf_pp_end_year)
    param_pp_num = _to_decimal(context.wf_pp_num)

    existing = connection.execute(
        f"SELECT PP_NUM, PP_END_YEAR FROM {PAY_PERIOD_TABLE}"
        " WHERE PP_NUM = ? AND PP_END_YEAR = ?",
        (param_pp_num, param_pp_end_year),
    ).fetchone()
    param_exists_flag = existing is not None
    branch = "PARAMETERS_EXIST" if param_exists_flag else "PARAMETERS_NOT_EXIST"
    context.emit(
        f"  rtr_Parameter_Non_Parameter -> {branch} ({router.groups[branch]})"
    )

    if param_exists_flag:
        target = (existing["PP_NUM"], existing["PP_END_YEAR"])
    else:
        # exp_Set_Date: TRUNC(SESSSTARTTIME) feeding lkp_New_Current_Pay_Period
        # on PP_START_DTE <= in_CURRENT_DATE AND PP_END_DTE >= in_CURRENT_DATE.
        current_date = context.session_start_time.date().isoformat()
        row = connection.execute(
            f"SELECT PP_NUM, PP_END_YEAR FROM {PAY_PERIOD_TABLE}"
            " WHERE PP_START_DTE <= ? AND PP_END_DTE >= ?",
            (current_date, current_date),
        ).fetchone()
        if row is None:
            raise SessionAborted(
                f"lkp_New_Current_Pay_Period returned no pay period covering {current_date}"
            )
        target = (row["PP_NUM"], row["PP_END_YEAR"])

    connection.execute(
        f"UPDATE {PAY_PERIOD_TABLE} SET CURR_PP_FLAG = 'Y'"
        " WHERE PP_NUM = ? AND PP_END_YEAR = ?",
        target,
    )
    connection.commit()
    context.emit(f"  set current pay period {target[1]}-{_pad_pp_num(target[0])}")


def run_verify_pay_calendar(
    folder: Folder, connection: sqlite3.Connection, context: RunContext, verify_file: Path
) -> None:
    """m_Pay_Calendar_Verify_Pay_Calendar.

    lkp_Current_Pay_Period counts the rows with CURR_PP_FLAG = 'Y' and
    exp_Check_Current_Flag either passes a confirmation string to
    PAY_PERIOD_VERIFY_FILE or aborts the session.
    """
    mapping = folder.mappings["m_Pay_Calendar_Verify_Pay_Calendar"]
    lookup_sql = mapping.transformation("lkp_Current_Pay_Period").attributes[
        "Lookup Sql Override"
    ]
    count_current = connection.execute(lookup_sql).fetchone()["COUNT_CURRENT"]

    if count_current == 1:
        current_flag_set = "!!!! Current flag has been properly set"
    elif not count_current:
        raise SessionAborted("!!!! There is no pay period set.")
    else:
        raise SessionAborted("!!!! There are more than one pay periods set to current.")

    _write_flat_file(folder, VERIFY_TARGET, verify_file, [{"SUBJECT": current_flag_set}])
    context.emit(f"  lkp_Current_Pay_Period COUNT_CURRENT = {count_current}")
    context.emit(f"  {current_flag_set}")
    context.emit(f"  wrote {verify_file}")


def run_build_message(
    folder: Folder, connection: sqlite3.Connection, context: RunContext, message_file: Path
) -> None:
    """m_Pay_Calendar_Build_Message.

    SQ_PAY_PERIOD filters on CURR_PP_FLAG = 'Y', exp_Initial builds v_SUBJECT and
    v_MESSAGE and stores them in $$MAP_SUBJECT / $$MAP_MESSAGE, and the session's
    post-session assignment copies those into $$WF_SUBJECT / $$WF_MESSAGE.
    """
    mapping = folder.mappings["m_Pay_Calendar_Build_Message"]
    source_filter = mapping.transformation("SQ_PAY_PERIOD").attributes["Source Filter"]
    row = connection.execute(
        f"SELECT PP_NUM, PP_END_YEAR, PP_START_DTE, PP_END_DTE, PAY_DTE"
        f" FROM {PAY_PERIOD_TABLE} WHERE {source_filter}"
    ).fetchone()
    if row is None:
        raise SessionAborted("SQ_PAY_PERIOD returned no current pay period")

    pp_num = _pad_pp_num(row["PP_NUM"])
    subject = (
        f"{_environment_prefix(context.repository_service_name)}"
        f"Pay Calendar Process Completed Successfully for: {row['PP_END_YEAR']}-{pp_num}"
    )
    message = "\n".join(
        [
            f"Current Pay Period = {pp_num}",
            f"Begin Date         = {_to_char_date(row['PP_START_DTE'])}",
            f"End Date           = {_to_char_date(row['PP_END_DTE'])}",
        ]
    )

    context.wf_subject = subject
    context.wf_message = message
    _write_flat_file(
        folder, MESSAGE_TARGET, message_file, [{"SUBJECT": subject, "MESSAGE": message}]
    )
    context.emit(f"  $$WF_SUBJECT = {subject}")
    context.emit(f"  wrote {message_file}")


def run_email_task(workflow: Workflow, task_name: str, context: RunContext) -> None:
    """Email task ``Email_Pay_Calendar``: sends $$WF_SUBJECT / $$WF_MESSAGE.

    The demo prints the composed message instead of handing it to an SMTP server.
    """
    task = workflow.email_tasks[task_name]
    resolved = {
        "$$WF_PAY_CALENDAR_EMAIL_LIST": context.wf_email_list,
        "$$WF_SUBJECT": context.wf_subject,
        "$$WF_MESSAGE": context.wf_message,
    }
    context.emit("  --- simulated email ---")
    context.emit(f"  To: {resolved.get(task.user_name, task.user_name)}")
    context.emit(f"  Subject: {resolved.get(task.subject, task.subject)}")
    for line in resolved.get(task.text, task.text).splitlines():
        context.emit(f"  {line}")
    context.emit("  --- end of email ---")


def run_workflow(
    folder: Folder,
    workflow_name: str,
    context: RunContext,
    seed_rows: list[dict[str, object]] | None = None,
) -> sqlite3.Connection:
    """Execute the workflow tasks in WORKFLOWLINK order, honouring Status conditions."""
    workflow = folder.workflows[workflow_name]
    connection = open_database(
        folder, seed_rows if seed_rows is not None else sample_pay_periods(context.session_start_time.date())
    )

    verify_session = workflow.sessions["s_Pay_Calendar_Verify_Pay_Calendar"]
    message_session = workflow.sessions["s_Pay_Calendar_Build_Message"]
    verify_file = context.output_dir / verify_session.output_files[VERIFY_TARGET]
    message_file = context.output_dir / message_session.output_files[MESSAGE_TARGET]

    handlers = {
        "s_Pay_Calendar_Reset_Pay_Calendar": lambda: run_reset_pay_calendar(
            folder, connection, context
        ),
        "s_Pay_Calendar_Set_Pay_Calendar": lambda: run_set_pay_calendar(
            folder, connection, context
        ),
        "s_Pay_Calendar_Verify_Pay_Calendar": lambda: run_verify_pay_calendar(
            folder, connection, context, verify_file
        ),
        "s_Pay_Calendar_Build_Message": lambda: run_build_message(
            folder, connection, context, message_file
        ),
        "Email_Pay_Calendar": lambda: run_email_task(workflow, "Email_Pay_Calendar", context),
    }

    statuses: dict[str, str] = {}
    context.emit(f"Workflow {workflow.name}: {workflow.description}")
    for task_name in workflow.execution_order():
        task_type = workflow.task_types[task_name]
        condition = workflow.link_condition(task_name)
        if condition and not _condition_met(condition, statuses):
            context.emit(f"[skipped] {task_name}: link condition not met ({condition})")
            statuses[task_name] = "Skipped"
            continue

        if task_type == "Start":
            context.emit(f"[{task_type}] {task_name}")
            statuses[task_name] = "Succeeded"
            continue

        context.emit(f"[{task_type}] {task_name}" + (f" -- when {condition}" if condition else ""))
        try:
            handlers[task_name]()
        except SessionAborted as error:
            statuses[task_name] = "Failed"
            context.emit(f"  ABORTED: {error}")
            raise
        statuses[task_name] = "Succeeded"

    return connection


def _condition_met(condition: str, statuses: dict[str, str]) -> bool:
    """Evaluate a ``$<task>.Status = Succeeded`` WORKFLOWLINK condition."""
    task, _, expected = condition.partition(".Status = ")
    return statuses.get(task.lstrip("$"), "") == expected.strip()
