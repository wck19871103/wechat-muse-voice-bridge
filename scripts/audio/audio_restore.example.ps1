# audio_restore.example.ps1
# Restore the ORIGINAL default audio devices after a call.
# The bridge position is call-only: if you leave it on, everyday sounds
# (music, videos, system audio) get swallowed by the virtual cable.
#
# Replace the two endpoint IDs with your real speaker / microphone IDs
# (see set_bridge_defaults.example.ps1 for how to discover them), copy to
# audio_restore.ps1, and run it the same interactive way after every call.

$WorkDir = 'C:\path\to\workdir'   # folder containing set_audio.ps1
$log = "$WorkDir\audio_restore.log"

"restore start" | Out-File $log -Encoding utf8
& powershell -STA -NoProfile -ExecutionPolicy Bypass -File "$WorkDir\set_audio.ps1" setid "{0.0.0.00000000}.{YOUR-SPEAKER-GUID}" *>> $log
& powershell -STA -NoProfile -ExecutionPolicy Bypass -File "$WorkDir\set_audio.ps1" setid "{0.0.1.00000000}.{YOUR-MICROPHONE-GUID}" *>> $log
& powershell -STA -NoProfile -ExecutionPolicy Bypass -File "$WorkDir\set_audio.ps1" list *>> $log
"restore end" | Out-File $log -Append -Encoding utf8
