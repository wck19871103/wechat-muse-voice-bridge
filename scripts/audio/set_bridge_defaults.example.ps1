# set_bridge_defaults.example.ps1
# Switch Windows default audio to the BRIDGE position for a call:
#   Render (playback)  = CABLE Input        (WeChat output -> Muse hears it)
#   Capture (recording)= Voicemeeter Out B1 (Muse output  -> WeChat sends it)
#
# 1. Copy this file to set_bridge_defaults.ps1
# 2. Replace the two endpoint IDs below with YOUR machine's IDs.
#    Discover them from the registry:
#      HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio\{Render,Capture}
#    or run:  powershell -STA -File set_audio.ps1 list
# 3. Run it from an interactive (desktop) session, e.g. a scheduled task
#    with LogonType=Interactive. Normal privilege is enough here — this
#    only flips audio defaults. Save one-shot RunLevel=Highest tasks for
#    installers/updaters that truly need elevation, and keep GUI apps you
#    drive at LIMITED (an elevated app makes UIPI block synthetic input).
#    An SSH session lives in session 0 and cannot reliably drive desktop
#    audio/GUI state.

$WorkDir = 'C:\path\to\workdir'   # folder containing set_audio.ps1

& powershell -STA -NoProfile -ExecutionPolicy Bypass -File "$WorkDir\set_audio.ps1" setid "{0.0.0.00000000}.{YOUR-CABLE-INPUT-GUID}"
& powershell -STA -NoProfile -ExecutionPolicy Bypass -File "$WorkDir\set_audio.ps1" setid "{0.0.1.00000000}.{YOUR-VOICEMEETER-OUT-B1-GUID}"
& powershell -STA -NoProfile -ExecutionPolicy Bypass -File "$WorkDir\set_audio.ps1" list |
    Out-File "$WorkDir\bridge_defaults.log" -Encoding utf8
