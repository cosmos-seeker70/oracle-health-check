import subprocess,sys
from datetime import datetime

iobjlimit=10
llimit=30
islimit=150
aslimit=90
usage=70
pdb = sys.argv[1] if len(sys.argv) > 1 else None
if pdb==None:
 print("Usage: python3 ora_chk.py <PDB_NAME>")
 sys.exit(2)
sess_sql="select 'SESS:'||status||':'||count(*) from v$session group by status;"
tbs_sql="select 'TS:'||tablespace_name||':'||round(used_percent) from dba_tablespace_usage_metrics;"
inv_sql="select 'INV:'||owner||':'||count(*) from dba_objects where status='INVALID' group by owner;"
long_sql="select 'LONG:'||username||'('||sid||')'||':'||round(last_call_et/60) from v$session where status='ACTIVE' and type='USER' and username is not null;"

import shutil
if shutil.which("sqlplus") is None:
    print("Error!! sqlplus not found - set ORACLE_HOME and PATH")
    sys.exit(2)

def run_sql(sql):
    script = ("set heading off feedback off pagesize 0\n"
              "whenever sqlerror exit failure\n"
              f"alter session set container={pdb};\n"
              + sql + "\nexit\n")
    p = subprocess.run(["sqlplus", "-s", "/ as sysdba"], input=script,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       universal_newlines=True)
    return p

def check(sql, tag, limit, label):
    breach = False
    error = False
    p = run_sql(sql)
    for line in p.stdout.splitlines():
#    print(line)
#    print(tag)
     if line.startswith(tag):
        parts = line.split(":")
        if len(parts) != 3:
         print("UNEXPECTED:", line)
         continue
        metric_name = parts[0].strip()
        if label == "Tablespace":
            u_pc = int(parts[2].strip())
            tbs = (parts[1].strip())
            category = "Problematic Tablespace" if u_pc >= usage else "Tablespace Within Limits"
            if u_pc >= usage:
                breach=True
                print(f"tbs: {tbs}, PercentUsed: {u_pc}, Status: {category}")
        elif label == "Session":
            metric_name="SESSIONS"
            sesstype=parts[1].strip()
            count = int(parts[2].strip())
            status="PASS"
            if sesstype=="ACTIVE" and count > aslimit:
             status = "FAIL"
            elif sesstype=="INACTIVE" and count > islimit:
             status = "FAIL"
            if status=='FAIL':
                breach=True
                print(f"State: {metric_name}, TYPE: {sesstype}, Count: {count}, Status: {status}")
        elif label == "Invalid":
             o_owner=parts[1].strip()
             o_cnt=int(parts[2].strip())
             if o_cnt > iobjlimit:
                breach=True
                print(f"Invalid object count of {o_owner}  -> {o_cnt} is more than the allowed threshold of:{iobjlimit}")
        elif label=="Long":
             o_sid=parts[1].strip()
             o_lc=int(parts[2].strip())
             if o_lc>llimit:
              breach=True
              print(f"Long Running Session : {o_sid} -->> {o_lc}")
     elif line:
         print("ORACLE SQL:", line)
    if p.returncode != 0:
      print(f"Error!! Oracle sql exited with code", p.returncode)
      error=True
    return breach, error


b1, e1 = check(tbs_sql, "TS:", usage, "Tablespace")
if b1:
    print(f"Tablespace threshold breached (usage should be less than {usage} percent)")
if e1:
    print("Error!! Underlying sql could not run for tablespace size check")
b2, e2 = check(sess_sql, "SESS:", aslimit, "Session")
if b2:
    print(f"Session check FAIL threshold breached count active {aslimit} OR inactive {islimit})")
if e2:
    print("Error!! sql could not run for session check")
b3, e3 = check(inv_sql, "INV", iobjlimit, "Invalid")
if b3:
    print(f"Invalid check FAILED threshold breached {iobjlimit}")
if e3:
    print("Error!! sql could not run for INVALID OBJECTS check")
b4, e4 = check(long_sql, "LONG:", llimit, "Long")
if b4:
    print(f"Long Running Sessions found breaching last call  threshold {llimit}")
if e4:
    print("Error!! sql could not run for Long running sessions check")


breach = b1 or b2 or b3 or b4
error = e1 or e2  or e3 or e4
result = 2 if error else (1 if breach else 0)
now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
with open("ora_health.log", "a") as f:
    f.write(f"{now} PDB={pdb} RESULT={result} breach={breach} error={error}\n")
sys.exit(result)
