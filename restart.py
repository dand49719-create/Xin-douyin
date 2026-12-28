import os, signal, subprocess, sys, time
target = sys.argv[1]
for pid in os.listdir("/proc"):
    if pid.isdigit() and int(pid) != os.getpid():
        try:
            cmd = open(f"/proc/{pid}/cmdline","rb").read().decode(errors="ignore").replace("\x00"," ")
            if target in cmd and "python3" in cmd and "restart.py" not in cmd:
                os.kill(int(pid), signal.SIGTERM); print("killed", pid)
        except Exception: pass
time.sleep(2)
log = open(f"./{target.replace('.py','.log')}","a")
subprocess.Popen(["python3", target], cwd=".", stdout=log, stderr=log,
                 stdin=subprocess.DEVNULL, start_new_session=True)
print("started", target)
