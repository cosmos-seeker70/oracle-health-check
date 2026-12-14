import subprocess,sys
from datetime import datetime

iobjlimit=2
islimit=50
aslimit=20
tlimit=50
pdb = sys.argv[1] if len(sys.argv) > 1 else None
sess_sql="select 'SESS:'||status||':'||count(*) from v$session group by status;"
tbs_sql="select 'TS:'||tablespace_name||':'||round(used_percent) from dba_tablespace_usage_metrics;"
inv_sql="select 'INV:'||owner||':'||count(*) from dba_objects where status='INVALID' group by owner;"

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
            category = "Problematic Tablespace" if u_pc >= tlimit else "Tablespace Within Limits"
            if u_pc > tlimit:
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
     elif line:
         print("ORACLE SQL:", line)
    if p.returncode != 0:
      print(f"Error!! Oracle sql exited with code", p.returncode)
      error=True
    return breach, error


b1, e1 = check(tbs_sql, "TS:", tlimit, "Tablespace")
if b1:
    print(f"Tablespace threshold breached (size {tlimit} percent)")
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


breach = b1 or b2 or b3
error = e1 or e2  or e3
result = 2 if error else (1 if breach else 0)
now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
with open("ora_health.log", "a") as f:
    f.write(f"{now} RESULT={result} breach={breach} error={error}\n")
sys.exit(result)
