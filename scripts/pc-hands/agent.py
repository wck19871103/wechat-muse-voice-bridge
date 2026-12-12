#!/usr/bin/env python3
"""pc-hands agent (Python): runs in the user's interactive session.

Watches cmd.json in its own folder; executes each new command id once and
writes result-<id>.json (+ shot-<id>.jpg for screenshots). No network use.
Stdlib + Pillow only. Commands: screenshot, click, dblclick, mousemove,
scroll, type (clipboard paste), key (e.g. "enter", "ctrl+a"), focus, launch,
wait.
"""
import ctypes
import json
import os
import subprocess
import sys
import time

from PIL import ImageGrab

DIR = os.path.dirname(os.path.abspath(__file__))
CMD_PATH = os.path.join(DIR, "cmd.json")
HEARTBEAT_PATH = os.path.join(DIR, "heartbeat.txt")
LASTID_PATH = os.path.join(DIR, "last_id.txt")
LOG_PATH = os.path.join(DIR, "agent.log")

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

# 64-bit handles must not be truncated to C int by ctypes defaults.
kernel32.GlobalAlloc.restype = ctypes.c_void_p
kernel32.GlobalAlloc.argtypes = [ctypes.c_uint, ctypes.c_size_t]
kernel32.GlobalLock.restype = ctypes.c_void_p
kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
user32.SetClipboardData.restype = ctypes.c_void_p
user32.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]
user32.OpenClipboard.argtypes = [ctypes.c_void_p]
user32.SendMessageTimeoutW.restype = ctypes.c_void_p
user32.SendMessageTimeoutW.argtypes = [ctypes.c_void_p, ctypes.c_uint,
                                       ctypes.c_void_p, ctypes.c_void_p,
                                       ctypes.c_uint, ctypes.c_uint,
                                       ctypes.POINTER(ctypes.c_void_p)]

MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_WHEEL = 0x0800
KEYEVENTF_KEYUP = 0x0002
CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002

VK = {
    "ctrl": 0x11, "control": 0x11, "alt": 0x12, "shift": 0x10, "win": 0x5B,
    "enter": 0x0D, "return": 0x0D, "esc": 0x1B, "escape": 0x1B, "tab": 0x09,
    "space": 0x20, "backspace": 0x08, "delete": 0x2E, "del": 0x2E,
    "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22,
    "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
    "insert": 0x2D, "capslock": 0x14,
}
for i in range(1, 13):
    VK["f%d" % i] = 0x70 + i - 1


def log(msg):
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as fh:
            fh.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except Exception:
        pass


def vk_for(token):
    token = token.strip().lower()
    if token in VK:
        return VK[token]
    if len(token) == 1:
        return ctypes.windll.user32.VkKeyScanW(ord(token)) & 0xFF
    raise ValueError("unknown key: %s" % token)


def key_tap(spec):
    parts = [p for p in spec.split("+") if p.strip()]
    codes = [vk_for(p) for p in parts]
    for code in codes:
        user32.keybd_event(code, 0, 0, 0)
    time.sleep(0.05)
    for code in reversed(codes):
        user32.keybd_event(code, 0, KEYEVENTF_KEYUP, 0)


def set_clipboard_text(text):
    data = text.encode("utf-16-le") + b"\x00\x00"
    for _ in range(5):
        if user32.OpenClipboard(0):
            break
        time.sleep(0.05)
    try:
        user32.EmptyClipboard()
        handle = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
        ptr = kernel32.GlobalLock(handle)
        ctypes.memmove(ptr, data, len(data))
        kernel32.GlobalUnlock(handle)
        user32.SetClipboardData(CF_UNICODETEXT, handle)
    finally:
        user32.CloseClipboard()


def do_click(x, y, double):
    user32.SetCursorPos(int(x), int(y))
    time.sleep(0.09)
    for i in range(2 if double else 1):
        if i:
            time.sleep(0.13)
        user32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
        time.sleep(0.06)
        user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)


def do_rclick(x, y):
    user32.SetCursorPos(int(x), int(y))
    time.sleep(0.09)
    user32.mouse_event(MOUSEEVENTF_RIGHTDOWN, 0, 0, 0, 0)
    time.sleep(0.06)
    user32.mouse_event(MOUSEEVENTF_RIGHTUP, 0, 0, 0, 0)


def do_screenshot(cmd_id):
    img = ImageGrab.grab(all_screens=True)
    screen_w, screen_h = img.size
    if screen_w > 1600:
        img = img.resize((1600, int(screen_h * 1600 / screen_w)))
    path = os.path.join(DIR, "shot-%s.jpg" % cmd_id)
    img.convert("RGB").save(path, "JPEG", quality=60)
    return {"screen_w": screen_w, "screen_h": screen_h,
            "image_w": img.size[0], "file": os.path.basename(path)}


def do_focus(process):
    ps = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "(Get-Process %s -ErrorAction SilentlyContinue | "
         "Where-Object {$_.MainWindowHandle -ne 0} | "
         "Select-Object -First 1).MainWindowHandle" % process],
        capture_output=True, text=True, timeout=20)
    out = (ps.stdout or "").strip()
    if not out or out == "0":
        return {"focused": False}
    hwnd = int(out)
    user32.ShowWindow(hwnd, 9)  # SW_RESTORE
    time.sleep(0.15)
    user32.SetForegroundWindow(hwnd)
    return {"focused": True}


def execute(cmd):
    action = cmd.get("action")
    if action == "screenshot":
        return do_screenshot(cmd["id"])
    if action == "click":
        do_click(cmd["x"], cmd["y"], False)
    elif action == "rclick":
        do_rclick(cmd["x"], cmd["y"])
    elif action == "dblclick":
        do_click(cmd["x"], cmd["y"], True)
    elif action == "mousemove":
        user32.SetCursorPos(int(cmd["x"]), int(cmd["y"]))
    elif action == "scroll":
        user32.SetCursorPos(int(cmd["x"]), int(cmd["y"]))
        time.sleep(0.08)
        user32.mouse_event(MOUSEEVENTF_WHEEL, 0, 0, int(cmd["delta"]), 0)
    elif action == "type":
        set_clipboard_text(str(cmd.get("text", "")))
        time.sleep(0.12)
        key_tap("ctrl+v")
    elif action == "key":
        key_tap(str(cmd["keys"]))
    elif action == "focus":
        return do_focus(str(cmd["process"]))
    elif action == "launch":
        subprocess.Popen([str(cmd["path"])], shell=False)
    elif action == "wait":
        time.sleep(min(int(cmd.get("ms", 0)), 10000) / 1000.0)
    elif action == "screenoff":
        # Broadcast WM_SYSCOMMAND / SC_MONITORPOWER(2=off) to power down the
        # display now; any later mouse/keyboard input wakes it again.
        res = ctypes.c_void_p(0)
        user32.SendMessageTimeoutW(ctypes.c_void_p(0xFFFF), 0x0112,
                                   ctypes.c_void_p(0xF170),
                                   ctypes.c_void_p(2), 2, 2000,
                                   ctypes.byref(res))
    else:
        raise ValueError("unknown action: %s" % action)
    return {}


def main():
    try:
        user32.SetProcessDPIAware()
    except Exception:
        pass
    last_id = ""
    if os.path.exists(LASTID_PATH):
        try:
            with open(LASTID_PATH, "r", encoding="utf-8") as fh:
                last_id = fh.read().strip()
        except Exception:
            pass
    log("agent started, last_id=%r" % last_id)
    while True:
        try:
            with open(HEARTBEAT_PATH, "w", encoding="utf-8") as fh:
                fh.write(time.strftime("%Y-%m-%dT%H:%M:%S"))
            if os.path.exists(CMD_PATH):
                with open(CMD_PATH, "r", encoding="utf-8") as fh:
                    cmd = json.load(fh)
                cmd_id = str(cmd.get("id", ""))
                if cmd_id and cmd_id != last_id:
                    last_id = cmd_id
                    with open(LASTID_PATH, "w", encoding="utf-8") as fh:
                        fh.write(last_id)
                    result = {"id": cmd_id, "ok": True, "info": {}}
                    try:
                        result["info"] = execute(cmd) or {}
                    except Exception as exc:
                        result["ok"] = False
                        result["error"] = str(exc)
                        log("cmd %s failed: %s" % (cmd_id, exc))
                    out_path = os.path.join(DIR, "result-%s.json" % cmd_id)
                    with open(out_path, "w", encoding="utf-8") as fh:
                        json.dump(result, fh, ensure_ascii=False)
        except Exception as exc:
            log("loop error: %s" % exc)
        time.sleep(0.3)


if __name__ == "__main__":
    main()
