#!/usr/bin/env python3
"""Run the migrated Pay Calendar pipeline end to end.

    python run_demo.py                          # system-date branch of the router
    python run_demo.py --pp-end-year 2026 --pp-num 3   # parameter branch
    python run_demo.py --parameter-file BIIS_parms.iparms
"""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path

from pipeline import PAY_PERIOD_TABLE, RunContext, SessionAborted, run_workflow
from powercenter_parser import Folder, parse_export

DEFAULT_XML = Path(__file__).resolve().parents[2] / "XML" / "Pay_Calendar"
DEFAULT_EMAIL_LIST = "biis-operators@example.gov"


def read_parameter_file(path: Path) -> dict[str, str]:
    """Read an Informatica parameter file (the workflow's Parameter Filename)."""
    parameters: dict[str, str] = {}
    for line in path.read_text(encoding="latin-1").splitlines():
        line = line.strip()
        if not line or line.startswith("[") or line.startswith(";") or "=" not in line:
            continue
        name, _, value = line.partition("=")
        parameters[name.strip()] = value.strip()
    return parameters


def describe_metadata(folder: Folder, workflow_name: str) -> None:
    workflow = folder.workflows[workflow_name]
    print(f"FOLDER {folder.name} (repository {folder.repository_name})")
    print(f"  SOURCE PAY_PERIOD fields: {', '.join(f.name for f in folder.source_fields)}")
    for name, fields in folder.targets.items():
        kind = folder.target_database_types[name]
        print(f"  TARGET {name} [{kind}]: {', '.join(f.name for f in fields)}")
    for name, mapping in folder.mappings.items():
        print(f"  MAPPING {name}: {len(mapping.transformations)} transformations, "
              f"{len(mapping.connectors)} connectors")
        for transformation in mapping.transformations.values():
            print(f"    - {transformation.type}: {transformation.name}")
    print(f"  WORKFLOW {workflow.name} parameter file: {workflow.parameter_filename}")
    print(f"  WORKFLOW variables: {', '.join(workflow.variables)}")
    for link in workflow.links:
        condition = link.condition or "(unconditional)"
        print(f"    {link.from_task} -> {link.to_task} when {condition}")
    print(f"  Execution order: {' -> '.join(workflow.execution_order())}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--xml", type=Path, default=DEFAULT_XML, help="PowerCenter export to parse")
    parser.add_argument("--workflow", default="wf_Pay_Calendar")
    parser.add_argument("--pp-end-year", default="", help="$$WF_PP_END_YEAR")
    parser.add_argument("--pp-num", default="", help="$$WF_PP_NUM")
    parser.add_argument("--parameter-file", type=Path, help="Informatica parameter file")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).resolve().parent / "output",
        help="stands in for $PMTargetFileDir",
    )
    parser.add_argument(
        "--repository-service-name",
        default="",
        help="$PMRepositoryServiceName (defaults to the REPOSITORY name in the export)",
    )
    parser.add_argument(
        "--email-list",
        default="",
        help=f"$$WF_PAY_CALENDAR_EMAIL_LIST (defaults to {DEFAULT_EMAIL_LIST})",
    )
    parser.add_argument("--show-metadata", action="store_true", help="print the parsed metadata")
    args = parser.parse_args()

    try:
        folder = parse_export(args.xml)
        parameters = read_parameter_file(args.parameter_file) if args.parameter_file else {}
    except (OSError, ValueError) as error:
        print(f"error: {error}")
        return 1
    if args.workflow not in folder.workflows:
        print(
            f"error: FOLDER {folder.name} has no WORKFLOW named {args.workflow}"
            f" (available: {', '.join(folder.workflows)})"
        )
        return 1

    if args.show_metadata:
        describe_metadata(folder, args.workflow)
        print()

    context = RunContext(
        session_start_time=datetime.now(),
        repository_service_name=args.repository_service_name or folder.repository_name,
        output_dir=args.output_dir,
        wf_pp_end_year=args.pp_end_year or parameters.get("$$WF_PP_END_YEAR", ""),
        wf_pp_num=args.pp_num or parameters.get("$$WF_PP_NUM", ""),
        wf_email_list=args.email_list
        or parameters.get("$$WF_PAY_CALENDAR_EMAIL_LIST", "")
        or DEFAULT_EMAIL_LIST,
    )
    print(
        f"$$WF_PP_END_YEAR={context.wf_pp_end_year!r} $$WF_PP_NUM={context.wf_pp_num!r} "
        f"SESSSTARTTIME={context.session_start_time:%m/%d/%Y %H:%M:%S}\n"
    )

    try:
        connection = run_workflow(folder, args.workflow, context)
    except SessionAborted as error:
        print(f"\nWorkflow failed: {error}")
        return 1

    current = connection.execute(
        f"SELECT PP_NUM, PP_END_YEAR, PP_START_DTE, PP_END_DTE, PAY_DTE"
        f" FROM {PAY_PERIOD_TABLE} WHERE CURR_PP_FLAG = 'Y'"
    ).fetchall()
    print("\nPAY_PERIOD rows with CURR_PP_FLAG = 'Y':")
    for row in current:
        print(f"  {dict(row)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
