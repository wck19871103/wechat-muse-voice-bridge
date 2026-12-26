#!/usr/bin/env python3
"""Driver for the pc-hands agent on a Windows PC.

Sends one command (JSON) to the agent via SSH, waits for result-<id>.json,
and for screenshots pulls the JPEG back with scp.

Setup: copy agent.py to a folder on the PC (e.g. C:\\Users\\<you>\\pc-hands),
run it in the interactive desktop session (Task Scheduler: logon trigger,
RunLevel LIMITED). Keep the agent — and every app it drives — at normal
privilege: if a target app runs elevated, Windows UIPI silently blocks
synthetic input (clicks land, typed text never arrives). Reach the PC
through an frp reverse tunnel (frps on a VPS, frpc on the PC; SSH connects
to the forwarded port) with key-based SSH; Tailscale also works and is
kept as a backup path.

Configuration via environment:
  PC_HANDS_HOST       ssh target, e.g. you@<your-vps-ip> (frp) or you@your-pc (Tailscale backup)
  PC_HANDS_KEY        path to the SSH private key (default ~/.ssh/id_ed25519)
  PC_HANDS_REMOTE_DIR remote agent folder, Windows path
                      (default C:\\Users\\<user>\\pc-hands, user taken from HOST)
  PC_HANDS_LOCAL_DIR  where screenshots are saved (default ./shots)

Usage:
  pchands.py status
  pchands.py shot
  pchands.py focus <process-name>
  pchands.py click X Y | rclick X Y | dblclick X Y | scroll X Y DELTA
  pchands.py type TEXT | key KEYS | launch PATH | wait MS
Coordinates are physical screen pixels (see the shot result for screen size;
screenshots are downscaled to 1600 px wide, so scale = screen_w / image_w).
"""
import base64
import json
import os
import subprocess
import sys
import time

HOST = os.environ.get("PC_HANDS_HOST", "you@your-pc")
KEY = os.path.expanduser(os.environ.get("PC_HANDS_KEY", "~/.ssh/id_ed25519"))
_user = HOST.split("@")[0] if "@" in HOST else "you"
REMOTE_DIR = os.environ.get(
    "PC_HANDS_REMOTE_DIR", "C:\\Users\\%s\\pc-hands" % _user)
LOCAL_DIR = os.path.expanduser(
    os.environ.get("PC_HANDS_LOCAL_DIR", "./shots"))
SSH_BASE = ["ssh", "-o", "StrictHostKeyChecking=no", "-i", KEY, HOST]
SCP_BASE = ["scp", "-o", "StrictHostKeyChecking=no", "-i", KEY]


def ssh_run(command, timeout=60):
    proc = subprocess.run(SSH_BASE + [command], capture_output=True,
                          timeout=timeout)
    return (proc.returncode,
            proc.stdout.decode("utf-8", errors="replace"),
            proc.stderr.decode("utf-8", errors="replace"))


def ps_encoded(script):
    b64 = base64.b64encode(script.encode("utf-16-le")).decode()
    return ssh_run("powershell -NoProfile -EncodedCommand %s" % b64)


def send_command(cmd, wait_secs=40):
    cmd_id = time.strftime("%H%M%S") + "-%d" % (os.getpid() % 10000)
    cmd["id"] = cmd_id
    payload = base64.b64encode(
        json.dumps(cmd, ensure_ascii=False).encode("utf-8")).decode()
    script = ("[IO.File]::WriteAllBytes('%s\\\\cmd.json', "
              "[Convert]::FromBase64String('%s'))" % (REMOTE_DIR, payload))
    code, out, err = ps_encoded(script)
    if code != 0:
        raise RuntimeError("failed to deliver command: %s %s" % (out, err))
    result_remote = "%s\\\\result-%s.json" % (REMOTE_DIR, cmd_id)
    deadline = time.time() + wait_secs
    while time.time() < deadline:
        code, out, err = ps_encoded(
            "if (Test-Path '%s') { Get-Content '%s' -Raw }"
            % (result_remote, result_remote))
        text = out.strip()
        if code == 0 and text:
            try:
                return json.loads(text)
            except json.JSONDecodeError:
                pass
        time.sleep(1.5)
    raise RuntimeError("timeout waiting for result of %s" % cmd_id)


def fetch_shot(cmd_id):
    os.makedirs(LOCAL_DIR, exist_ok=True)
    local = os.path.join(LOCAL_DIR, "shot-%s.jpg" % cmd_id)
    remote_dir_fwd = REMOTE_DIR.replace("\\", "/")
    remote = "%s:%s/shot-%s.jpg" % (HOST, remote_dir_fwd, cmd_id)
    proc = subprocess.run(SCP_BASE + [remote, local], capture_output=True,
                          timeout=180)
    if proc.returncode != 0:
        raise RuntimeError("scp failed: %s"
                           % proc.stderr.decode("utf-8", errors="replace"))
    return local


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return 1
    action = args[0]
    if action == "shot":
        action = "screenshot"
    if action == "status":
        code, out, err = ps_encoded(
            "Get-Content '%s\\\\heartbeat.txt' -Raw" % REMOTE_DIR)
        print("agent heartbeat:", out.strip() if code == 0 else err.strip())
        return 0
    cmd = {"action": action}
    if action in ("click", "rclick", "dblclick", "mousemove"):
        cmd["x"], cmd["y"] = int(args[1]), int(args[2])
    elif action == "scroll":
        cmd["x"], cmd["y"], cmd["delta"] = int(args[1]), int(args[2]), int(args[3])
    elif action == "type":
        cmd["text"] = " ".join(args[1:])
    elif action == "key":
        cmd["keys"] = args[1]
    elif action == "focus":
        cmd["process"] = args[1]
    elif action == "launch":
        cmd["path"] = args[1]
    elif action == "wait":
        cmd["ms"] = int(args[1])
    result = send_command(cmd)
    print(json.dumps(result, ensure_ascii=False))
    if action == "screenshot" and result.get("ok"):
        print("saved:", fetch_shot(result["id"]))
    return 0 if result.get("ok") else 2


if __name__ == "__main__":
    sys.exit(main())
