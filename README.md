# Oracle Health Check (Python)

A small health check for an Oracle CDB/PDB, written for cron or a monitoring agent.

## Checks
- **Tablespace usage** from dba_tablespace_usage_metrics, flags any tablespace above the % limit
- **Sessions** from v$session, separate limits for ACTIVE and INACTIVE
- **Invalid objects** from dba_objects, flags any owner above the count limit
- - **Long-running sessions** from v$session, flags active user calls running longer than the minute limit

## Run
    python3 ora_chk.py <PDB_NAME>

Runs as the oracle OS user (`sqlplus -s / as sysdba`). Thresholds are set at the top of the script. Python 3.6+.

## Exit codes
| Code | Meaning |
|------|---------|
| 0 | All checks passed |
| 1 | One or more thresholds breached |
| 2 | SQL or connection error (all checks still run) |

Each run appends one line to ora_health.log:

    2026-12-14 09:08:16 RESULT=1 breach=True error=False

## Cron example
    */30 * * * * cd /home/oracle/scripts && python3 ora_chk.py PROD || mail -s "DB health alert" dba@example.com < ora_health.log

## Design notes
- `whenever sqlerror exit failure` so a wrong container gives an error, not a false PASS
- Parses only tagged lines (TS:, SESS:, INV:) so ORA- messages can't be misread as data
- One check() function serves all three checks, so a new check is one SQL line and one call
