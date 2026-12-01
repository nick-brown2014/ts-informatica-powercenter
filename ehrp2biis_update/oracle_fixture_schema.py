"""Emit fixture DDL for a disposable Oracle Free database, not for deployment."""

from pathlib import Path
import xml.etree.ElementTree as ET


EXPORT = Path(__file__).resolve().parents[1] / "XML" / "EHRP2BIIS_UPDATE"
KEY = {"EMPLID", "EMPL_RCD", "EFFDT", "EFFSEQ"}


def oracle_type(field):
    kind = field.get("DATATYPE")
    precision = int(field.get("PRECISION"))
    scale = int(field.get("SCALE"))
    if kind in {"date", "date/time"}:
        return "date"
    if kind in {"varchar2", "char", "string"}:
        return f"varchar2({precision})" if kind == "string" else f"{kind}({precision})"
    if kind in {"number", "number(p,s)", "decimal", "integer"}:
        return f"number({precision},{scale})"
    if kind == "text":
        return "clob"
    raise ValueError(f"Unrecognized export datatype: {kind}")


def table(schema, name, fields, required=()):
    columns = [
        f'{field.get("NAME")} {oracle_type(field)}'
        + (" not null" if field.get("NAME") in required else "")
        for field in fields
    ]
    print(f"create table {schema}.{name} (\n    " + ",\n    ".join(columns) + "\n);")
    if schema == "ehrp":
        print(f"grant select, insert on {schema}.{name} to nknight;")


def main():
    root = ET.parse(EXPORT)
    print("""whenever sqlerror exit sql.sqlcode
alter session set container = FREEPDB1;
create user ehrp no authentication quota unlimited on users;
create user nknight identified by "FixtureOnly_31" quota unlimited on users;
grant create session, create procedure to nknight;""")
    for source in root.findall(".//SOURCE"):
        table(source.get("OWNERNAME").lower(), source.get("NAME"), source.findall("SOURCEFIELD"), KEY)
    for target in root.findall(".//TARGET"):
        fields = target.findall("TARGETFIELD")
        table("nknight", target.get("NAME"), fields, {f.get("NAME") for f in fields if f.get("NULLABLE") == "NOTNULL"})
    for lookup in root.findall(".//TRANSFORMATION[@TYPE='Lookup Procedure']"):
        name = lookup.find("TABLEATTRIBUTE[@NAME='Lookup table name']").get("VALUE")
        fields = [f for f in lookup.findall("TRANSFORMFIELD") if f.get("PORTTYPE").startswith("LOOKUP")]
        table("nknight" if name == "SEQUENCE_NUM_TBL" else "ehrp", name, fields)


if __name__ == "__main__":
    main()
