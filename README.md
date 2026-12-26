# Muse on Your PC: Remote Control → WeChat → Voice Calls

**The full pipeline that takes an AI assistant (Muse) from a cloud chat box to a working presence on your Windows PC — operating WeChat, sending voice messages, and answering WeChat voice calls in real time.**

Most agent setups stop at "the model can chat". This repo documents — as runnable skills and scripts — the three layers that had to be built (and debugged) to go further, end to end:

| Layer | What it does | Guide |
|---|---|---|
| **1 · Connect** | frp reverse tunnel + SSH into the PC (Tailscale kept as a backup path), interactive scheduled tasks for anything that needs the desktop session, long-lived process discipline | [skills/01-pc-connection](skills/01-pc-connection/SKILL.md) |
| **2 · Control** | `pc-hands`: a tiny agent living in the desktop session (file protocol — screenshots, clicks, typing) + the operating discipline for driving WeChat safely | [skills/02-pc-hands-wechat](skills/02-pc-hands-wechat/SKILL.md) |
| **3 · Voice** | VB-CABLE + Voicemeeter audio bridge: WeChat voice-message bubbles, recording/transcription, and a **live two-way bridge between a WeChat call and a Muse voice session** | [skills/03-voice-and-calls](skills/03-voice-and-calls/SKILL.md) |

```
[Agent host] ──frp tunnel / SSH──→ [Windows PC · session 0: commands & files]
                                     │ interactive tasks (/IT; GUI apps run LIMITED — see lessons)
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
- **Elevated is the wrong default for GUI tasks.** A scheduled task that launches a GUI app (WeChat included) must run at normal privilege (`/RL LIMITED`). If the app runs as administrator, Windows UIPI silently blocks all synthetic input — clicks land, typed text never arrives (this burned a whole evening on 2026-12-20). The only exception: installers/updaters that genuinely need elevation — run those from a one-shot Highest task and delete it right after.
- **Some windows ignore synthetic clicks entirely.** When both a remote clicker and a highest-privilege clicker fail, switch channels: activate the window and drive it with SendKeys. One task, many channels — use whichever works per step.
- **"Not found in the UI" ≠ "feature doesn't exist."** Check the app version and the official changelog before concluding. (WeChat PC voice messages existed since 4.1.9 — behind a different button than the dictation mic.)
- **A proxy TUN can silently stop an app's media downloads.** With Clash TUN mode (gVisor stack) on, WeChat Moments images stopped downloading completely — text kept flowing, zero image files landed — and downloads resumed the moment TUN was switched off (proven 2026-12-25). Production setting: TUN permanently off, system-proxy mode only. Related red lines: never force-kill the proxy core (Clash Verge/mihomo) — it leaves the system proxy/DNS pointing at a dead process; and never remotely disable/enable a NIC or change the default route/DNS unless a tested auto-rollback is armed first and a return path exists that doesn't cross the component you are changing.
- **A wedged updater can look like an app bug.** WeChat's updater asks for UAC elevation on the secure desktop; with nobody there to click, it sat stuck for days — and that pending update, not the app, was why image downloads had stalled for a week. The fix: start the updater from a one-shot elevated scheduled task and let the app exit normally so it can swap its files. General rule: when a data channel silently stops flowing, root-cause it the same day — first question: *"what changed at the breakpoint?"* (pending updates, version bumps, config changes that day).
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

- Windows 10/11 PC: WeChat ≥ 4.1.9 (production currently runs 4.2.2.13), Muse desktop client, Python 3 + Pillow (for the agent)
- A reverse tunnel for SSH: [frp](https://github.com/fatedier/frp) (frps on a small VPS + frpc on the PC, kept alive by a scheduled task); [Tailscale](https://tailscale.com/) as a backup path; Windows OpenSSH Server
- [VB-Audio Virtual Cable](https://vb-audio.com/Cable/) + [Voicemeeter Banana](https://vb-audio.com/Voicemeeter/banana.htm) (free) for layer 3
- An agent runtime that can SSH, read screenshots, and follow the skills (Muse, or any agent with shell + vision)

## Privacy note

Everything here is sanitized: endpoint GUIDs (they're per-machine anyway), usernames, IPs and account names from the original working setup have been replaced with placeholders/env vars. Discover your own values with the tools in the guides — never copy someone else's IDs.

## Verified

The full pipeline runs in daily production (Windows 11, WeChat 4.2.2.13), last re-verified 2026-12-26: the frp/SSH channel drives the PC every day for group watching, a native WeChat voice-message morning greeting (sent daily since 2026-12-23), and Moments reposting; the WeChat↔Muse live voice-call bridge remains up. The original end-to-end test was on 2026-12-12 (WeChat 4.2.0.53): remote connection stable, WeChat operated via screenshots/clicks/typing, voice bubble sent and transcribed correctly, and a live voice call completed with two-way real-time audio, confirmed by the caller, with default audio restored and log-verified afterwards.

## License

MIT
