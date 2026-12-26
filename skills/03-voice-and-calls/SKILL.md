# 03 · 语音消息 + 微信通话 ↔ Muse 通话真联通

前置：`01-pc-connection` 通道与 `02-pc-hands-wechat` 桌面控制已就绪。本模块只管音频：发语音消息、录音转写、以及把微信通话与 Muse 语音会话实时桥接。

让 AI 助手在 Windows 电脑上接听微信语音通话：机主在手机微信里打电话，助手在同一台电脑的 Muse 客户端语音会话里实时听、实时回话，双向实时语音。

核心认知（先破除误解）：**Muse 有 PC 客户端，它的语音通话走 PC 的音频设备**；微信通话也在同一台 PC 上。两边用虚拟声卡＋混音台交叉接线，就能互相听见——不需要协议 Hook、不需要手机自动化。

## 架构（信号流）

```
手机微信 ──通话── PC 微信（走系统默认音频设备）
  微信输出 → 默认播放 CABLE Input ──→ CABLE Output ──→ Muse 客户端输入（分应用指定）
  微信输入 ← 默认录音 Voicemeeter Out B1 ←─ Voicemeeter Input 条 B1 ←─ Muse 客户端输出（分应用指定 Voicemeeter Input）
                                                                          └ A1 → 物理扬声器（本机可旁听）
```

桥接 = **系统默认设备**（给微信）＋**Windows 分应用声音路由**（给 Muse 客户端）。分应用设置存一次即可，不用每次重配。

组件：VB-CABLE（虚拟声卡，免费）、VoiceMeeter Banana（混音台，免费）、Muse PC 客户端、微信 PC 版（≥4.1.9；现行 4.2.2.13）。

## 端点发现

每台机器的端点 GUID 都不同，**不要抄别人的 ID**。查全量端点：注册表 `HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio\{Render,Capture}` 各子键 Properties（state=1 为启用），或用 `scripts/audio/set_audio.ps1 list` 看默认设备。你需要记下六个：CABLE Input、Voicemeeter Input、物理扬声器、CABLE Output、Voicemeeter Out B1、物理麦克风。

注意：VB-CABLE 可能装出两组端点，其中一组是死的（录音峰值恒 0）。用 `scripts/audio/record_test.ps1` 实测峰值确认活线，别猜。

## 一次性配置

1. 装 VB-CABLE：先把驱动证书预信任到 LocalMachine TrustedPublisher，再用**交互式计划任务**（LogonType=Interactive、RunLevel=Highest）跑安装程序；SSH 会话在 session 0 里装驱动/操作 GUI 都会出问题。（装驱动属提权例外：一次性任务、用完即删。普通 GUI 程序的任务权限口径见 `01` 步骤 7——一律 LIMITED。）
2. 装 VoiceMeeter Banana：某些安装窗口不吃模拟点击（无障碍/权限隔离），点击无效时改用同一交互任务里 `AppActivate` 激活窗口＋`SendKeys` 发 ENTER——**灵活换通道，别死磕一种输入方式**。装完重启一次。
3. VoiceMeeter 内部：A1 输出选物理扬声器；虚拟条 Voicemeeter Input 的 **A1 与 B1 都点亮**。
4. Muse 分应用路由：设置 → 声音 → 音量合成器，应用「Muse」输出＝Voicemeeter Input、输入＝CABLE Output。前置条件：先在 Muse 客户端里开一次语音通话，它才会出现在列表里。

## 打一通电话（四步）

前置纪律：要操作机主电脑屏幕的活，先停掉会抢屏的其他自动化任务，干完恢复并读回确认。

1. **开 VoiceMeeter**：交互式计划任务启动 `voicemeeterpro.exe`，截图确认窗口在桌面、配置还在。（SSH 直起的进程在 session 0、无窗口。）
2. **切桥接默认**：跑 `scripts/audio/set_bridge_defaults.ps1`：默认播放＝CABLE Input、默认录音＝Voicemeeter Out B1，读日志回读确认。
3. **Muse 客户端开语音**：聚焦客户端窗口，点「通话」，截图确认出现计时与挂断按钮。
4. **微信拨号**：聚焦微信 → 进目标对话 → 点顶栏电话图标 →「语音通话」→ 对方接听即通。**坐标每次按当轮截图校准**，不要套用旧坐标（窗口几何、缩放比都会变）。

结束时两边都确认挂断（截图核对通话窗消失）。

## 收尾（每通必做）

1. 跑 `scripts/audio/audio_restore.ps1` 把默认设备恢复为物理扬声器＋物理麦克风，读日志确认。**桥接位是通话专用位，不恢复的话日常声音会被虚拟线吞掉。**
2. 清理本次临时计划任务；VoiceMeeter 本体可留运行。

## 附属能力

- **微信语音消息（气泡）**：微信 PC ≥4.1.9 支持，入口在输入框右下角「发送」旁的麦克风，或按住右 Alt 说话。`scripts/audio/alt_voice.py`：按住右 Alt＋把 TTS 音频播进 CABLE Input，松开自动发送。注意左侧工具栏的麦克风是「语音输入（听写）」，不是发语音——**在 UI 里没找到 ≠ 功能不存在，先查版本与官方更新记录再下结论**。这条原生语音已投入日常生产：自 2026-12-23 起每天用它在群里发语音早安，连续多日实测成功。
- **录音/转写**：`scripts/audio/record_test.ps1` 用 WASAPI 抓默认录音端点存 WAV 并报峰值，可做「录下来→转文字」的半双工对讲（延迟约十几秒一轮）；真联通打通后优先用实时通话。

## 通用坑

- 桌面 GUI 程序一律经交互式计划任务启动/操作；SSH 进程在 session 0 无窗口。
- 拉起普通 GUI 程序的计划任务用普通权限（/RL LIMITED）：程序被提权运行后，UIPI 会挡死合成输入（见 `01` 步骤 7）。只有装驱动/装更新才用一次性 Highest 任务。
- 高完整性窗口可能不吃合成点击 → 换键盘通道（SendKeys），或换其他通道组合（远程桌面点击、浏览器接管、SSH 查杀进程各有所长，按环节搭配）。
- 截图坐标与 Win32 坐标可能不是同一套：非 DPI 感知进程用逻辑坐标，DPI 感知用物理坐标，先确认再换算。
- 命令超时报错 ≠ 操作失败：先查文件/进程/日志的实际状态，再决定是否重做。
- 默认音频切换后必须读回验证，不凭「脚本跑过了」下结论。

## 实测记录

2026-12-12 在 Windows 11 ＋ 微信 4.2.0.53 上完整实测：双向实时对话成功，接听方当场确认打通；通话后默认音频恢复并读回日志验证。本仓库脚本即实测所用脚本的脱敏版（端点 ID、路径已替换为占位符）。

2026-12-26 复核：全链路在生产环境每日运行（群值守、每日微信原生语音早安、朋友圈跟发），微信已升级至 4.2.2.13；微信↔Muse 实时语音通话桥保持打通状态。
