"""Parser for the Informatica PowerCenter XML export of the Pay_Calendar folder.

The parser reads the repository export with ``xml.etree.ElementTree`` and exposes
the metadata the migrated pipeline needs at runtime: source/target field lists,
mapping transformations (including their port expressions) and connectors, and
the workflow task graph built from ``WORKFLOWLINK`` conditions.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Field:
    name: str
    datatype: str
    precision: str
    scale: str
    nullable: str = ""
    keytype: str = ""


@dataclass
class Port:
    name: str
    porttype: str
    datatype: str
    expression: str = ""
    default_value: str = ""
    group: str = ""


@dataclass
class Transformation:
    name: str
    type: str
    description: str
    ports: list[Port] = field(default_factory=list)
    attributes: dict[str, str] = field(default_factory=dict)
    groups: dict[str, str] = field(default_factory=dict)

    def port(self, name: str) -> Port | None:
        return next((p for p in self.ports if p.name == name), None)

    def expression(self, port_name: str) -> str:
        port = self.port(port_name)
        return port.expression if port else ""


@dataclass
class Connector:
    from_instance: str
    from_field: str
    to_instance: str
    to_field: str


@dataclass
class Mapping:
    name: str
    description: str
    transformations: dict[str, Transformation] = field(default_factory=dict)
    connectors: list[Connector] = field(default_factory=list)
    instances: dict[str, str] = field(default_factory=dict)
    variables: list[str] = field(default_factory=list)

    def transformation(self, name: str) -> Transformation:
        return self.transformations[name]

    def downstream(self, instance: str) -> list[Connector]:
        return [c for c in self.connectors if c.from_instance == instance]


@dataclass
class SessionInfo:
    name: str
    mapping_name: str
    description: str
    output_files: dict[str, str] = field(default_factory=dict)
    pre_session_assignments: list[tuple[str, str]] = field(default_factory=list)
    post_session_assignments: list[tuple[str, str]] = field(default_factory=list)


@dataclass
class EmailTask:
    name: str
    user_name: str
    subject: str
    text: str


@dataclass
class WorkflowLink:
    from_task: str
    to_task: str
    condition: str


@dataclass
class Workflow:
    name: str
    description: str
    task_types: dict[str, str] = field(default_factory=dict)
    links: list[WorkflowLink] = field(default_factory=list)
    sessions: dict[str, SessionInfo] = field(default_factory=dict)
    email_tasks: dict[str, EmailTask] = field(default_factory=dict)
    variables: list[str] = field(default_factory=list)
    parameter_filename: str = ""

    def execution_order(self) -> list[str]:
        """Task names in dependency order, following WORKFLOWLINK edges from Start."""
        successors: dict[str, list[str]] = {}
        indegree: dict[str, int] = {name: 0 for name in self.task_types}
        for link in self.links:
            successors.setdefault(link.from_task, []).append(link.to_task)
            indegree[link.to_task] = indegree.get(link.to_task, 0) + 1

        ready = sorted(name for name, degree in indegree.items() if degree == 0)
        order: list[str] = []
        while ready:
            current = ready.pop(0)
            order.append(current)
            for successor in sorted(successors.get(current, [])):
                indegree[successor] -= 1
                if indegree[successor] == 0:
                    ready.append(successor)
        if len(order) != len(indegree):
            raise ValueError(f"Workflow {self.name} task graph contains a cycle")
        return order

    def link_condition(self, to_task: str) -> str:
        for link in self.links:
            if link.to_task == to_task:
                return link.condition
        return ""


@dataclass
class Folder:
    name: str
    repository_name: str
    source_fields: list[Field]
    targets: dict[str, list[Field]]
    target_database_types: dict[str, str]
    mappings: dict[str, Mapping]
    workflows: dict[str, Workflow]


def _fields(element: ET.Element, tag: str) -> list[Field]:
    return [
        Field(
            name=child.get("NAME", ""),
            datatype=child.get("DATATYPE", ""),
            precision=child.get("PRECISION", ""),
            scale=child.get("SCALE", ""),
            nullable=child.get("NULLABLE", ""),
            keytype=child.get("KEYTYPE", ""),
        )
        for child in element.findall(tag)
    ]


def _attributes(element: ET.Element) -> dict[str, str]:
    return {
        child.get("NAME", ""): child.get("VALUE", "")
        for child in element.findall("ATTRIBUTE")
    }


def _parse_transformation(element: ET.Element) -> Transformation:
    transformation = Transformation(
        name=element.get("NAME", ""),
        type=element.get("TYPE", ""),
        description=element.get("DESCRIPTION", ""),
        attributes={
            child.get("NAME", ""): child.get("VALUE", "")
            for child in element.findall("TABLEATTRIBUTE")
        },
        groups={
            child.get("NAME", ""): child.get("EXPRESSION", "")
            for child in element.findall("GROUP")
        },
    )
    for child in element.findall("TRANSFORMFIELD"):
        transformation.ports.append(
            Port(
                name=child.get("NAME", ""),
                porttype=child.get("PORTTYPE", ""),
                datatype=child.get("DATATYPE", ""),
                expression=child.get("EXPRESSION", ""),
                default_value=child.get("DEFAULTVALUE", ""),
                group=child.get("GROUP", ""),
            )
        )
    return transformation


def _parse_mapping(element: ET.Element) -> Mapping:
    mapping = Mapping(name=element.get("NAME", ""), description=element.get("DESCRIPTION", ""))
    for child in element.findall("TRANSFORMATION"):
        transformation = _parse_transformation(child)
        mapping.transformations[transformation.name] = transformation
    for child in element.findall("INSTANCE"):
        mapping.instances[child.get("NAME", "")] = child.get("TRANSFORMATION_TYPE", "")
    for child in element.findall("CONNECTOR"):
        mapping.connectors.append(
            Connector(
                from_instance=child.get("FROMINSTANCE", ""),
                from_field=child.get("FROMFIELD", ""),
                to_instance=child.get("TOINSTANCE", ""),
                to_field=child.get("TOFIELD", ""),
            )
        )
    mapping.variables = [
        child.get("NAME", "") for child in element.findall("MAPPINGVARIABLE")
    ]
    return mapping


def _parse_session(element: ET.Element) -> SessionInfo:
    session = SessionInfo(
        name=element.get("NAME", ""),
        mapping_name=element.get("MAPPINGNAME", ""),
        description=element.get("DESCRIPTION", ""),
    )
    for extension in element.findall("SESSIONEXTENSION"):
        filename = _attributes(extension).get("Output filename", "")
        if filename:
            session.output_files[extension.get("SINSTANCENAME", "")] = filename
    for component in element.findall("SESSIONCOMPONENT"):
        pairs = [
            (pair.get("NAME", ""), pair.get("VALUE", ""))
            for pair in component.findall("VALUEPAIR")
        ]
        if component.get("TYPE", "") == "Pre-session variable assignment":
            session.pre_session_assignments = pairs
        elif component.get("TYPE", "") == "Post-session success variable assignment":
            session.post_session_assignments = pairs
    return session


def _parse_workflow(element: ET.Element) -> Workflow:
    workflow = Workflow(
        name=element.get("NAME", ""),
        description=element.get("DESCRIPTION", ""),
        parameter_filename=_attributes(element).get("Parameter Filename", ""),
    )
    for child in element.findall("TASK"):
        if child.get("TYPE", "") == "Email":
            attributes = _attributes(child)
            workflow.email_tasks[child.get("NAME", "")] = EmailTask(
                name=child.get("NAME", ""),
                user_name=attributes.get("Email User Name", ""),
                subject=attributes.get("Email Subject", ""),
                text=attributes.get("Email Text", ""),
            )
    for child in element.findall("SESSION"):
        session = _parse_session(child)
        workflow.sessions[session.name] = session
    for child in element.findall("TASKINSTANCE"):
        workflow.task_types[child.get("NAME", "")] = child.get("TASKTYPE", "")
    for child in element.findall("WORKFLOWLINK"):
        workflow.links.append(
            WorkflowLink(
                from_task=child.get("FROMTASK", ""),
                to_task=child.get("TOTASK", ""),
                condition=child.get("CONDITION", ""),
            )
        )
    workflow.variables = [
        child.get("NAME", "")
        for child in element.findall("WORKFLOWVARIABLE")
        if child.get("USERDEFINED", "") == "YES"
    ]
    return workflow


def parse_export(xml_path: Path, folder_name: str = "Pay_Calendar") -> Folder:
    """Parse a PowerCenter export and return the metadata of a single FOLDER."""
    tree = ET.parse(xml_path)
    root = tree.getroot()
    repository = root.find("REPOSITORY")
    if repository is None:
        raise ValueError(f"{xml_path} has no REPOSITORY element")
    folder_element = next(
        (f for f in repository.findall("FOLDER") if f.get("NAME") == folder_name), None
    )
    if folder_element is None:
        raise ValueError(f"{xml_path} has no FOLDER named {folder_name}")

    source_element = folder_element.find("SOURCE")
    if source_element is None:
        raise ValueError(f"FOLDER {folder_name} has no SOURCE element")

    targets: dict[str, list[Field]] = {}
    target_database_types: dict[str, str] = {}
    for target in folder_element.findall("TARGET"):
        name = target.get("NAME", "")
        targets[name] = _fields(target, "TARGETFIELD")
        target_database_types[name] = target.get("DATABASETYPE", "")

    mappings = {}
    for element in folder_element.findall("MAPPING"):
        mapping = _parse_mapping(element)
        mappings[mapping.name] = mapping

    workflows = {}
    for element in folder_element.findall("WORKFLOW"):
        workflow = _parse_workflow(element)
        workflows[workflow.name] = workflow

    return Folder(
        name=folder_name,
        repository_name=repository.get("NAME", ""),
        source_fields=_fields(source_element, "SOURCEFIELD"),
        targets=targets,
        target_database_types=target_database_types,
        mappings=mappings,
        workflows=workflows,
    )
