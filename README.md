# Muse on Your PC: Remote Control → WeChat → Voice Calls

**The full pipeline that takes an AI assistant (Muse) from a cloud chat box to a working presence on your Windows PC — operating WeChat, sending voice messages, and answering WeChat voice calls in real time.**

Most agent setups stop at "the model can chat". This repo documents — as runnable skills and scripts — the three layers that had to be built (and debugged) to go further, end to end:

| Layer | What it does | Guide |
|---|---|---|
| **1 · Connect** | Tailscale + SSH into the PC, interactive scheduled tasks for anything that needs the desktop session, long-lived process discipline | [skills/01-pc-connection](skills/01-pc-connection/SKILL.md) |
| **2 · Control** | `pc-hands`: a tiny agent living in the desktop session (file protocol — screenshots, clicks, typing) + the operating discipline for driving WeChat safely | [skills/02-pc-hands-wechat](skills/02-pc-hands-wechat/SKILL.md) |
| **3 · Voice** | VB-CABLE + Voicemeeter audio bridge: WeChat voice-message bubbles, recording/transcription, and a **live two-way bridge between a WeChat call and a Muse voice session** | [skills/03-voice-and-calls](skills/03-voice-and-calls/SKILL.md) |

```
[Agent host] ──Tailscale/SSH──→ [Windows PC · session 0: commands & files]
                                     │ interactive tasks (/IT, Highest)
                                     ▼
                               [Desktop session: pc-hands agent]
                                     │ screenshots / clicks / typing
                                     ▼
                               [WeChat PC] ←──audio bridge──→ [Muse desktop voice session]
                                     ▲                              ▲
                               Windows default devices        per-app audio routing
                                     └──── VB-CABLE + Voicemeeter ────┘
                                     ▲
                               [Owner's phone: WeChat call]
```

## Highlights / hard-won lessons

- **SSH can't touch the desktop.** Session-0 processes have no windows. Anything GUI — starting apps, focusing windows, changing default audio — must go through an interactive (desktop-session) scheduled task.
- **Some windows ignore synthetic clicks entirely.** When both a remote clicker and a highest-privilege clicker fail, switch channels: activate the window and drive it with SendKeys. One task, many channels — use whichever works per step.
- **"Not found in the UI" ≠ "feature doesn't exist."** Check the app version and the official changelog before concluding. (WeChat PC voice messages existed since 4.1.9 — behind a different button than the dictation mic.)
- **One screen, one driver.** Concurrent automations sharing a desktop will type into each other's windows. Serialize screen work; pause watchers before a manual task, restore them after — and read the state back.
- **The bridge position is call-only.** After a call, restore the real speaker/mic as default devices and verify from the log, or everyday audio vanishes into the virtual cable.

## Contents

- `SKILL.md` — master skill: pipeline overview, global rules, acceptance checklist
- `skills/01-pc-connection/SKILL.md`, `skills/02-pc-hands-wechat/SKILL.md`, `skills/03-voice-and-calls/SKILL.md` — the three layer playbooks
- `scripts/pc-hands/agent.py` — desktop agent (stdlib + Pillow only; file protocol, no network listener)
- `scripts/pc-hands/pchands.py` — agent-side driver (env-configured SSH target)
- `scripts/audio/set_audio.ps1` — list/switch Windows default audio endpoints
- `scripts/audio/set_bridge_defaults.example.ps1` / `audio_restore.example.ps1` — enter/leave the call bridge position
- `scripts/audio/alt_voice.py` — send a WeChat voice-message bubble (hold Right-Alt + play audio into the cable)
- `scripts/audio/record_test.ps1` — WASAPI capture + peak metering (find the live cable pair)

## Requirements

- Windows 10/11 PC: WeChat ≥ 4.1.9, Muse desktop client, Python 3 + Pillow (for the agent)
- [Tailscale](https://tailscale.com/), Windows OpenSSH Server
- [VB-Audio Virtual Cable](https://vb-audio.com/Cable/) + [Voicemeeter Banana](https://vb-audio.com/Voicemeeter/banana.htm) (free) for layer 3
- An agent runtime that can SSH, read screenshots, and follow the skills (Muse, or any agent with shell + vision)

## Privacy note

Everything here is sanitized: endpoint GUIDs (they're per-machine anyway), usernames, IPs and account names from the original working setup have been replaced with placeholders/env vars. Discover your own values with the tools in the guides — never copy someone else's IDs.

## Verified

Full pipeline tested end-to-end on 2026-12-12 (Windows 11, WeChat 4.2.0.53): remote connection stable, WeChat operated via screenshots/clicks/typing, voice bubble sent and transcribed correctly, and a live WeChat↔Muse voice call completed with two-way real-time audio, confirmed by the caller. Default audio restored and log-verified afterwards.

## License

MIT
