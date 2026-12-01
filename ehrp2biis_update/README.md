# wf_EHRP2BIIS_UPDATE

This replaces only `wf_EHRP2BIIS_UPDATE`. The original [PowerCenter export](../XML/EHRP2BIIS_UPDATE) is unchanged. The package reads the existing Oracle objects and inserts the connected fields into the existing Oracle targets; it does not create production tables.

## Install and run

1. Confirm the database provides the objects shown below, with the export's types and direct `SELECT` grants on the `EHRP` sources to the `NKNIGHT` package owner. The package is definer-rights; if the runner uses a different account, it needs `EXECUTE ON NKNIGHT.EHRP2BIIS_UPDATE`, not access to personnel tables. The export uses `INFO_NATE` for the relational source/targets and the degree-session instance, and `$Source` for other lookup instances ([2655–2657](../XML/EHRP2BIIS_UPDATE#L2655-L2657), [2687–2755](../XML/EHRP2BIIS_UPDATE#L2687-L2755)). Verify that these resolve to the same data as the schema-qualified names used here; use database views/synonyms at those names if required by the deployment. Oracle must use a Gregorian calendar and binary comparisons, and the database clock must align with the afterload job.
2. Install as `NKNIGHT` with SQL*Plus. No connection details are embedded:

   ```sh
   sqlplus NKNIGHT@SERVICE_ALIAS @ehrp2biis_update.sql
   python3 -m venv .venv
   . .venv/bin/activate
   python3 -m pip install -r requirements.txt
   ```

3. Set the environment variables below and invoke `python3 run_ehrp2biis_update.py`. There are no mapping-parameter arguments (export [745–2562](../XML/EHRP2BIIS_UPDATE#L745-L2562), empty session parameter filename at [2759](../XML/EHRP2BIIS_UPDATE#L2759)). Supply a schedule externally if needed; the export schedules daily runs [2605–2611](../XML/EHRP2BIIS_UPDATE#L2605-L2611).

| Variable | Meaning |
| --- | --- |
| `EHRP2BIIS_ORACLE_USER` | Required Oracle login with permission to call the package. |
| `EHRP2BIIS_ORACLE_PASSWORD` | Required Oracle password; provide via the job's secret store. |
| `EHRP2BIIS_ORACLE_DSN` | Required Oracle service DSN for python-oracledb. |
| `EHRP2BIIS_SMTP_HOST` | Optional trusted SMTP relay, without authentication or TLS; unset to skip and log that no success mail was sent. |
| `EHRP2BIIS_SMTP_PORT` | Relay port; defaults to `25`. |
| `EHRP2BIIS_MAIL_FROM` | Envelope/message sender; required when a relay is configured. |
| `EHRP2BIIS_MAIL_TO` | Comma-separated success recipients; defaults to the exported `Chingchiuan.Chen@hhs.gov`. Override when testing on a relay. |

Run only after the existing preload has staged the action keys and `NKNIGHT.SEQUENCE_NUM_TBL` contains a valid seed for each staged effective year. [ehrp2biis_preload:36–47](../ehrp2biis_preload#L36-L47) invokes the external `step01`; that script is not in this migration. Run [ehrp2biis_afterload.sql](../ehrp2biis_afterload.sql) separately and only after a successful commit. It normalizes the retained-step zero sentinel ([9–17](../ehrp2biis_afterload.sql#L9-L17)), advances the sequence ([37–52](../ehrp2biis_afterload.sql#L37-L52)), reconciles and reports using the tracking/action IDs ([93–171](../ehrp2biis_afterload.sql#L93-L171)), and truncates the staged keys ([284–286](../ehrp2biis_afterload.sql#L284-L286)). Serialize the preload → migration → afterload chain and do not automatically replay a committed run; this is an insert-only workflow that does not claim or advance its seeds.

## Export lineage

The workflow links `Start` directly and unconditionally to `s_m_EHRP2BIIS_UPDATE` ([2615](../XML/EHRP2BIIS_UPDATE#L2615), [2782–2784](../XML/EHRP2BIIS_UPDATE#L2782-L2784)).

| Export component | Oracle or runner equivalent |
| --- | --- |
| `s_m_EHRP2BIIS_UPDATE` / `m_EHRP2BIIS_UPDATE` | `NKNIGHT.EHRP2BIIS_UPDATE.RUN_SESSION`, one unconditional `INSERT ALL`, returning counts for the three targets. |
| `SQ_PS_GVT_JOB` [1040](../XML/EHRP2BIIS_UPDATE#L1040) | `source_rows`: inner join `EHRP.PS_GVT_JOB` and `NKNIGHT.NWK_NEW_EHRP_ACTIONS_TBL` on `EMPLID`, `EMPL_RCD`, `EFFDT`, `EFFSEQ`; preserve stage multiplicity, consume `ORDER BY PS_GVT_JOB.EFFDT` in the event-ID analytic. No extra filters or pre/post SQL [1042–1048](../XML/EHRP2BIIS_UPDATE#L1042-L1048). |
| `exp_GET_EFFDT_YEAR`, `lkp_OLD_SEQUENCE_NUMBER` [746–761](../XML/EHRP2BIIS_UPDATE#L746-L761); event ID variables [1219–1223](../XML/EHRP2BIIS_UPDATE#L1219-L1223) | Left lookup `NKNIGHT.SEQUENCE_NUM_TBL` on `EHRP_YEAR = year(EFFDT)`. Event ID is `EHRP_SEQ_NUMBER + ROW_NUMBER() OVER (PARTITION BY effective_year ORDER BY effdt)`, so the first row is seed + 1, then increment until the next year. The same ID feeds all targets. |
| Lookup conditions | The four-key match (same fields as the source join) applies to `PS_GVT_EMPLOYMENT` [1142–1143](../XML/EHRP2BIIS_UPDATE#L1142-L1143), `PS_GVT_PERS_NID` [1189–1190](../XML/EHRP2BIIS_UPDATE#L1189-L1190), `PS_GVT_AWD_DATA` [1442–1443](../XML/EHRP2BIIS_UPDATE#L1442-L1443), `PS_GVT_EE_DATA_TRK` [1494–1495](../XML/EHRP2BIIS_UPDATE#L1494-L1495), `PS_HE_FILL_POS` [1537–1538](../XML/EHRP2BIIS_UPDATE#L1537-L1538), `PS_GVT_CITIZENSHIP` [1582–1583](../XML/EHRP2BIIS_UPDATE#L1582-L1583), and `PS_GVT_PERS_DATA` [1741–1742](../XML/EHRP2BIIS_UPDATE#L1741-L1742). All are optional, use one matching lookup row, and leave outputs null if no match. |
| Lookup SQL overrides | Tracking [1490](../XML/EHRP2BIIS_UPDATE#L1490): `SELECT DISTINCT` date, all four keys and WIP status. Status is **not** a lookup predicate. Person [1737](../XML/EHRP2BIIS_UPDATE#L1737): join to stage on all four keys. Degree [1915–1920](../XML/EHRP2BIIS_UPDATE#L1915-L1920): filter `JPM_CAT_TYPE = 'DEG' AND EFF_STATUS = 'A'`, then match only `JPM_PROFILE_ID = EMPLID` (no latest-effective-date or other key added). |
| `exp_MAIN2BIIS`, `exp_PERS_DATA` | Pass through the linked person columns [1770–1789](../XML/EHRP2BIIS_UPDATE#L1770-L1789) and map only connected outputs [1969–2557](../XML/EHRP2BIIS_UPDATE#L1969-L2557). Port expressions [1218–1406](../XML/EHRP2BIIS_UPDATE#L1218-L1406) translate to SQL expressions: zero-to-null amounts, blank-to-null codes, agency/legal text, schedule and appointment cases, award/pay and expiry cases, citizenship, TSP, submitted date (tracker date or job `ACTION_DT`), probation date, load date and `NKYYYYMMDD` load ID. |
| `EHRP_RECS_TRACKING_TBL`, `NWK_ACTION_PRIMARY_TBL`, `NWK_ACTION_SECONDARY_TBL` | Insert 10, 124 and 34 connected columns respectively; omit unconnected columns. Export types: [260–271](../XML/EHRP2BIIS_UPDATE#L260-L271), [272–533](../XML/EHRP2BIIS_UPDATE#L272-L533), [534–744](../XML/EHRP2BIIS_UPDATE#L534-L744). All three share target load order 1 [2558–2560](../XML/EHRP2BIIS_UPDATE#L2558-L2560); no Router or Update Strategy is defined [745–1947](../XML/EHRP2BIIS_UPDATE#L745-L1947). Writers enable Insert and disable truncation/upsert [2687–2722](../XML/EHRP2BIIS_UPDATE#L2687-L2722); although Update/Delete writer options are enabled, the session treats source rows as Insert [2763](../XML/EHRP2BIIS_UPDATE#L2763). |
| `on_success_mail` [2662–2668](../XML/EHRP2BIIS_UPDATE#L2662-L2668) | On commit, send `%s-%e` (session name/status, rendered `s_m_EHRP2BIIS_UPDATE-Succeeded`) with `%g` (the runner session log attached as `s_m_EHRP2BIIS_UPDATE.log`, filename from [2757](../XML/EHRP2BIIS_UPDATE#L2757)). See Informatica's [email variables](https://docs.informatica.com/integration-cloud/cloud-data-integration-for-powercenter/current-version/workflow-basics-guide/sending-email/working-with-post-session-email/email-variables-and-format-tags.html). Mail errors are warnings after commit. |
| Failure [2681–2686](../XML/EHRP2BIIS_UPDATE#L2681-L2686) | The named failure component is an empty variable-assignment task, **not a Failure Email**. No `on_failure_mail` is configured for this session. Log failure and exit nonzero; roll back an open transaction. |

```text
Start → run_session
for each staged key joined to PS_GVT_JOB (retain all matches):
    look up one row per matching lookup key, or use null lookup outputs
    event ID = effective-year seed + EFFDT-ordered ordinal within that year
    apply the XML column expressions, then insert into all three targets
if Oracle completes: commit, log all three counts, attempt the exported success email
otherwise: roll back, log the failure, exit nonzero without sending email
```

## Parity notes

- The source only sorts by `EFFDT`, so ties can receive different event IDs than PowerCenter. `Use Any Value` selects one whole lookup row and prevents a multiplying join, but a non-unique key can pick a different row than the PowerCenter cache. Compare using unique lookup keys (particularly year seeds) and separate equal-date ties when reconciling.
- The legacy session can commit every 10,000 rows, writes bad files, and has rollback-on-errors off and stop-on-errors set to zero ([2586](../XML/EHRP2BIIS_UPDATE#L2586), [2687–2722](../XML/EHRP2BIIS_UPDATE#L2687-L2722), [2763–2768](../XML/EHRP2BIIS_UPDATE#L2763-L2768)). This replacement is atomic across the three targets; no bad files/partial loads. A missing seed yields a null event ID and violates the exported mandatory target column rather than synthesizing an ID. Oracle enforces target types rather than reproducing PowerCenter reject behavior and low-precision floating point mode ([2775](../XML/EHRP2BIIS_UPDATE#L2775)).
- Date columns stay Oracle `DATE`. From the date-to-text connector for `AS_OF_DAY` ([501](../XML/EHRP2BIIS_UPDATE#L501), [2078](../XML/EHRP2BIIS_UPDATE#L2078)), use the ten-character date portion of the exported format [2575](../XML/EHRP2BIIS_UPDATE#L2575). Capture one Oracle `TRUNC(SYSDATE)` at session entry for consistent load fields ([1325–1333](../XML/EHRP2BIIS_UPDATE#L1325-L1333)); the PowerCenter runtime clock may differ around midnight. `RETND1_STEP_CD` ([639](../XML/EHRP2BIIS_UPDATE#L639)) preserves the exact zero text the afterload checks, with Oracle integer text for nonzero steps. Verify legacy implicit conversion for nonzero steps and any overlength/invalid input values against representative BIIS data.
- Several targets declare narrower text than the input ports (for example `EMPLID`, `EMP_RESID_STREET_NAME`, and `EDUCATION_LEVEL_CD`). No implicit truncation is assumed: if the live Oracle width is exceeded, the load fails atomically. Confirm truncation and character-length semantics on representative data before cutover.
- The export does not contain Oracle connection definitions, grants, indexes, triggers, production defaults or PowerCenter service settings. Confirm these and check performance/concurrency, time zone, and exact PowerCenter session-log/status rendering in deployment. SMTP's attachment contains runner log text, not the proprietary PowerCenter log.

## Local checks

```sh
python3 -m py_compile run_ehrp2biis_update.py oracle_fixture_schema.py test_run_ehrp2biis_update.py
python3 -m unittest discover -v
```

`test_run_ehrp2biis_update.py` fakes Oracle and SMTP to check orchestration and mail. To compile and test the **actual package** against synthetic Oracle tables, start a fresh, disposable Oracle Free container (no published ports) and wait for it to report healthy. Run the following from this directory with Bash. The fixture accounts/password and grants are only for that disposable container:

```sh
docker run --rm -d --name ehrp2biis-update-oracle \
  container-registry.oracle.com/database/free:latest
# After the container reports healthy:
set -o pipefail
{
  python3 oracle_fixture_schema.py &&
  printf '%s\n' 'connect nknight/FixtureOnly_31@//localhost:1521/FREEPDB1' &&
  sed -n '1,$p' ehrp2biis_update.sql test_oracle_fixture.sql
} | docker exec -i ehrp2biis-update-oracle sqlplus -s -L / as sysdba
docker stop ehrp2biis-update-oracle
```

The SQL fixture checks the empty stage, the cross-year increment and shared IDs, staging duplicates and nonmatching keys, multiple lookup matches, lookup overrides and expression cases, load date/ID formats, caller rollback, and atomic failure with a missing year seed. No BIIS DSN or real SMTP relay was provided; neither production-schema parity nor actual mail delivery is verified.
