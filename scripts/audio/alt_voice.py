"""alt_voice.py - send a WeChat voice MESSAGE on Windows WeChat 4.1.9+:
foreground Weixin, click the input box (logical coords), hold RIGHT ALT
while playing WAV into the default render device (CABLE Input), release
Alt to send. Usage: pythonw alt_voice.py WAV RESULTFILE
"""
import ctypes
import json
import sys
import time
import winsound

user32 = ctypes.windll.user32
VK_RMENU = 0xA5
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004


def find_weixin():
    found = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def cb(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True
        buf = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(hwnd, buf, 256)
        if buf.value == "微信":
            found.append(hwnd)
            return False
        return True

    user32.EnumWindows(cb, 0)
    return found[0] if found else 0


def key_event(vk, up=False):
    scan = user32.MapVirtualKeyW(vk, 0)
    flags = KEYEVENTF_EXTENDEDKEY | (KEYEVENTF_KEYUP if up else 0)
    user32.keybd_event(vk, scan, flags, 0)


def main():
    wav, result_path = sys.argv[1], sys.argv[2]
    out = {"ok": False}
    try:
        hwnd = find_weixin()
        out["weixin_hwnd"] = hwnd
        if hwnd:
            user32.SetForegroundWindow(hwnd)
            time.sleep(0.8)
            out["foreground_is_weixin"] = user32.GetForegroundWindow() == hwnd
        # click input box (logical coords: physical 900,1180 / 1.5)
        user32.SetCursorPos(600, 787)
        time.sleep(0.2)
        user32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
        time.sleep(0.05)
        user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
        time.sleep(0.4)
        key_event(VK_RMENU, up=False)
        time.sleep(0.5)
        winsound.PlaySound(wav, winsound.SND_FILENAME)
        time.sleep(0.3)
        key_event(VK_RMENU, up=True)
        out["ok"] = True
    except Exception as e:  # noqa
        out["error"] = str(e)
    with open(result_path, "w", encoding="utf-8") as f:
        json.dump(out, f)


if __name__ == "__main__":
    main()
