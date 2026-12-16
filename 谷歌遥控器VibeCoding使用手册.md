# 谷歌遥控器 Vibe Coding 详细使用手册

适用硬件：Google Chromecast 语音遥控器（G9N9N / GA01919），Google TV Streamer 遥控器（GY3LE）部分支持。
整理日期：2026-11-14。内容来自各项目官方 README 与文档，链接见文末。未真机验证的条目已单独标注。

---

## 1. 这是什么，为什么火

把电视遥控器变成 AI 编程的"语音话筒 + 审批手柄"：

- **按住语音键说话，松开结束**，文字直接落在当前光标处（Claude Code、Codex、Cursor、Qoder、Antigravity、ChatGPT 的输入框都行）。
- **方向键 / OK / YouTube / Netflix 等 14 个键**映射成键盘鼠标动作：上下滚轮看输出、左右切会话、YouTube=同意（Enter）、Netflix=拒绝（Esc）。
- 靠在椅子上、在房间走动都能给 Agent 下指令，不用回键盘。

为什么值得：vibe coding 的瓶颈是"人给模型打字的速率"。说话每分钟 300 字以上，打字再快也追不上;而电视遥控器天生适合这件事——实体大按键盲按定位准、握持舒服、两节 7 号电池续航数月。硬件便宜：原装 G9N9N 十几美元（国内几十到百元），兼容款十几元起（有批次风险，见第 3 节）。

## 2. 工作原理（两条独立链路）

```
语音链路：遥控器麦克风 → 蓝牙 ATVV 协议(16kHz IMA-ADPCM 压缩音频)
        → 电脑端工具解码 → 虚拟声卡/虚拟麦克风 → 输入法/听写工具识别 → 光标处出字

按键链路：遥控器 HID 按键报文 → 工具拦截/映射 → 模拟键盘快捷键(Enter/Esc/Tab/滚轮…)
```

要点：

- 桥接工具**本身不做语音识别**。识别快慢、标点、中英混说、口语润色全由你选的输入法或听写工具决定。
- 语音和按键是两套机制：语音走普通蓝牙 GATT 连接，一般不需要管理员;按键映射在 Windows 上要注入蓝牙 HID 驱动宿主，需要一次提权（详见 4.7）。
- 遥控器语音键**必须按住说话**，松手即停（G9N9N 硬件行为，"点按开始/再按结束"做不到）。

## 3. 硬件准备与选购

### 3.1 型号

| 型号 | 说明 | 支持情况 |
|---|---|---|
| **G9N9N**（电池仓内印 GA01919） | Chromecast with Google TV（2020）语音遥控器，本手册主角 | Windows VibeMote：语音+按键实测可用;macOS Remote Buddy：语音可用、单键映射不支持;Linux ATVVoice：已验证 |
| **GY3LE** | Google TV Streamer（2024）遥控器 | VibeMote 未实测;Remote Buddy 计划支持中。买前确认 |
| 十几元"适用谷歌"兼容款 | 外观相同，批次差异大 | 能用不少，但有翻车批次（见下） |

### 3.2 兼容款验货（重要）

VibeMote 作者实测（2026-09-15）：同一链接买的两支都标 G9N9N/GA01919 的兼容款，一支语音+按键全好，另一支 GATT 直接报 `Insufficient Authentication`，服务表里没有 ATVV 语音服务，**语音不可能工作**，换一支同款又正常。

挑选三步：

1. 下单前问卖家："支持语音（ATVV）吗？是不是原装 G9N9N / GA01919？"
2. 到手配对后看程序日志的设备身份行：`VID&0218d1_PID&9450` 与原装一致，是好迹象。
3. 日志若直接说"没有语音服务 / 缺少 ATVV 特征"且排除其他客户端占用后仍如此 → 退换货，别折腾软件。

原理上需要两个能力同时存在：ATVV 语音服务（UUID `ab5e0001`，音频 `ab5e0003`）+ 标准 HID 按键报文。"能蓝牙配对"不等于兼容。

### 3.3 按键布局与配对

- 正面：语音键（话筒图标，Google Assistant 键）、方向环+OK、返回、主页、YouTube、Netflix、音量±、静音；侧面/顶部：电源、输入源。
- 供电：2 节 AAA（7 号）电池。
- **进配对模式：同时按住「返回 + 主页」，直到遥控器 LED 闪烁。**
- 遥控器休眠后连不上是正常的：按任意键唤醒，几秒内自动重连。

## 4. 方案选择（按操作系统）

| 系统 | 工具 | 许可 | 能力 |
|---|---|---|---|
| **Windows 10/11 x64** | **VibeMote**（Tilkmilk/vibe-mote） | MIT | 语音 + 14 键映射，中文网页控制台，针对 Claude Code/Codex 有预设 |
| macOS 14+ | Remote Buddy（zfdang/remote-buddy） | GPL-3.0 | 语音完整;G9N9N 单键映射不支持，OK+方向=Enter（实验性） |
| Linux（BlueZ+PipeWire） | ATVVoice（b0o/ATVVoice） | MIT | 仅语音，做成 PipeWire 虚拟麦克风 |

下面第 5 节 Windows 最详细，第 6 节 macOS，第 7 节 Linux。

---

## 5. Windows 详细步骤（VibeMote）

### 5.1 下载选包

到 https://github.com/Tilkmilk/vibe-mote/releases/latest 下载，三选一：

| 包 | 大小 | 适合 |
|---|---|---|
| `vibe-mote-offline-v1.zip` | 约 61MB | **推荐**。自带 Python + 全部依赖（含按键映射用的 frida），解压双击就能跑 |
| `vibe-mote-offline-voice-v1.zip` | 约 14MB | **只要语音**、怕杀软误报/公司电脑。不含 frida，没有按键映射 |
| `vibe-mote-v1.zip` | 约 900KB | 机器已装 Python 3.10+ 时用 |

### 5.2 安装

**路线 0（最省事）**：解压 → 双击 `启动遥控器.vbs` → 界面顶部横幅点「全部安装」→ 装完点「重启客户端」。全程不敲命令，依赖自动走国内镜像（腾讯云→中科大→阿里云→华为云→官方），装在程序目录的 `.venv` 里，不污染系统。

**路线 A（手动，已装 Python）**：

```bat
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
:: 要按键映射才需要（约130MB，可选）：
.venv\Scripts\python -m pip install -r requirements-keys.txt
:: 然后双击 启动遥控器.vbs
```

**离线部署**：在有网机器上 `python -m pip download -r requirements.txt -d wheels`（按键映射再加 `-r requirements-keys.txt`），把 `wheels\` 塞进程序目录整个拷走，程序检测到就优先离线安装。

**路线 B（让 AI 帮你装）**：把仓库地址和它的 `AGENTS.md` 丢给任意 AI 编程助手，让它按手册执行。

### 5.3 首次准备清单（界面首页一屏摆齐，从上往下点）

| 项 | 必需？ | 说明 |
|---|---|---|
| 运行依赖 | 必需 | bleak/sounddevice（语音）+ frida（按键映射），点「全部安装」 |
| 虚拟声卡 VB-CABLE | 必需（语音前提） | 点「一键安装」，**一次 UAC + 重启**（见 5.5） |
| 千问输入法「允许注入」 | 用千问才需要 | 程序首次启动自动打开，无需管理员 |
| 开机自启 | 可选 | 一键开关 |
| 一键优化（免 UAC） | 可选 | 点一次（要管理员），之后 frida 不再弹提权框，且计划任务每 5 分钟自检拉起 |

### 5.4 配对遥控器

Windows 设置 → 蓝牙和其他设备 → 添加设备 → 同时按住遥控器**返回 + 主页**进配对模式 → 列表里选中配对。

### 5.5 虚拟声卡 VB-CABLE（语音的物理前提）

1. 界面首页或「设置 → 虚拟声卡」点一键安装（包内带了官方安装器，没带会先从官网下约 1.3MB）。
2. 弹一次 UAC（声卡安装器自己的要求）→ 在它窗口里点 **Install Driver** → **重启一次系统**。
3. 装好后，**只在输入法的麦克风设置里**选 `CABLE Output (VB-Audio Virtual Cable)`。**系统默认录音设备保持真实麦克风**，否则所有用默认麦克风的程序都会收到静音。

命名看起来"反了"是正常的（从线缆自己的角度命名）：

| 在 Windows 哪里 | 名字 | 谁用 |
|---|---|---|
| 播放设备 | `CABLE Input` | VibeMote 把遥控器声音写进去 |
| 录制设备 | `CABLE Output` | 输入法从这里读 ← **选这个** |

链路：`遥控器麦克风 → VibeMote → CABLE Input(播放) → 虚拟线 → CABLE Output(录制) → 输入法`。

没声音按顺序查：① 程序日志有没有「音频出口已开启 → 写入 CABLE Input」;② 输入法选的是不是 CABLE Output;③ CABLE Input 和 CABLE Output 两侧音量是否被静音/归零（重装声卡后常见）。用「设置 → 诊断 → 麦克风自检」可看实测峰值。

### 5.6 输入法 / 听写工具配置

在输入法自己的语音设置里把麦克风指到 CABLE Output，并设好语音快捷键：

- **千问输入法**：VibeMote 首次启动自动写「允许注入」开关（用户环境变量 + 重启千问进程，免管理员）。预设里有它。
- **搜狗 / 微信输入法**：预设支持，按向导配语音快捷键。
- **Windows 自带语音输入（Win+H）**：预设在列。注意 Win+H 的麦克风跟随系统默认录音设备，与"系统默认保持真麦"的规则可能冲突，以程序预设向导实测为准（此条未验证）。
- 想要**完全离线**：接本地 Whisper 类听写工具，把它的输入设备指到 CABLE Output 即可（通用做法，未针对 VibeMote 验证）。

### 5.7 按键映射（可选，但这是"审批手柄"的灵魂）

语音不依赖它;不装 frida 时方向键/OK 等映射不可用，其余照常。

- 完整包已带 frida，界面点「安装按键映射依赖」即可;`-voice` 包之后补装有两条路：联网点同一按钮（约 47MB，走国内镜像），或离线把 `frida-*-win_amd64.whl` 丢进 `wheels\` 再点按钮。
- 首次挂载要**一次管理员**（frida 往蓝牙 HID 驱动宿主注入并注册临时助手服务）;点过「一键优化」后由最高权限计划任务代劳，不再弹。
- 网页控制台 `http://127.0.0.1:8787`：状态、按键映射（遥控器实物图点选改键）、语音、设置、日志。支持**预设方案**：目标应用（WorkBuddy / Codex / Claude Code / 通用）× 输入法（千问 / 搜狗 / 微信 / Windows 自带）一键配好整套，可导出/导入、恢复推荐。

默认键位：

| 遥控器键 | 默认动作 |
|---|---|
| 语音键 | 按住说话 → 出字 |
| 上 / 下 | 滚轮上/下（按住连滚，轻点一格） |
| 左 / 右 | 上一个 / 下一个会话（预设可改） |
| **YouTube** | **同意（Enter）** |
| **NETFLIX** | **拒绝（Esc）** |
| OK / 返回 / 主页 / 电源 / 输入源 / 静音 / 音量± | 控制台里随便改 |

### 5.8 接上 AI 编程工具实战

建议顺序：先拿记事本验证"按住说话→出字"通路，再进工具。

- **终端类（Claude Code、Codex CLI）**：光标停在终端输入行 → 按住语音键说需求 → 松手出字 → 按 YouTube 键（Enter）发送;Agent 请求确认时，YouTube=批准、Netflix=拒绝。上下键滚看长输出，左右键切会话。终端里第三方输入法语音的兼容性建议先实测一轮。
- **IDE / 桌面类（Cursor、Qoder、Antigravity、ChatGPT、Claude 桌面）**：点一下对话输入框 → 按住说话 → 松手 → 检查文字 → 发送。
- 口述 prompt 的技巧：先说目标和约束，再说验收标准（"改完跑一遍测试"）；长而固定的前缀（代码审查模板、项目约定）做成控制台里的常用语/宏一键上屏。
- **安全习惯**：把"发送/批准"留给自己按一下，不要映射成语音结束自动回车——说错话直接进 Agent 的代价比多按一次键大。

### 5.9 风险与限制（提前知道）

- **管理员权限**：语音本身不要管理员，但装 VB-CABLE 要一次 UAC+重启;按键映射首次挂载要一次提权。**完全拿不到管理员权限的机器走不通这条路**（需 IT 协助）。
- **杀软/EDR**：frida 的模块名在多家杀软特征库里，可能误报或静默隔离（症状：`keys.ready` 一直 false）。处理：程序目录加白名单。语音不受影响。
- **带内核反作弊的游戏**可能因注入行为起不来——玩游戏前退出客户端（或不用按键映射）。
- 按键映射依赖 Windows 蓝牙 HID 的**未公开 IOCTL**，系统或 frida 更新后可能静默失效;失效时程序优雅降级：语音照常，映射停用并写日志。
- 注入目标是蓝牙 HID 驱动宿主，理论上它崩了会连带蓝牙键鼠掉线（作者实测未遇到;真发生就重启客户端或拔插适配器）。
- **同一时间只能一个客户端连遥控器**（BLE 只给第一个客户端完整服务表）。开着别的同类工具会报「缺少 ATVV 特征」。
- 不开测试模式、不关 Secure Boot、不装自己的驱动、界面只监听 127.0.0.1、无埋点不收集数据（MIT 开源，作者请求商用先联系授权）。

### 5.10 排障速查

| 现象 | 原因 | 解决 |
|---|---|---|
| 日志刷「连接超时」 | 遥控器休眠 | 按任意键，3 秒内自动连上 |
| 「缺少 ATVV 特征」 | 别的客户端占着 / 双实例 | 关其它客户端;点「重启整个客户端」 |
| 所有麦克风电平都是 0 | 系统默认录音被设成 CABLE Output | 声音设置里把默认改回真实麦克风;跑「麦克风自检」 |
| 按语音键没反应（千问） | 「允许注入」没开 | 「语音」页点按钮 |
| 方向键/OK 没反应，日志 `TransportError` | 杀软拦注入（公司电脑常见） | IT 加白名单;放行前语音照常用 |
| `Insufficient Authentication` | 链路没完成配对加密 | 删除设备 → 返回+主页重新配对 → 重启客户端 |
| 只有语音键不行，日志「没扫到广播」 | 系统 HID 攥着唯一 BLE 连接 | 程序会自动关开一次蓝牙解卡;手动：按任意键唤醒→关开蓝牙→拔电池 10 秒 |
| 蓝牙设备全没了 | 蓝牙电台被禁用 | 设备管理器启用 Intel Wireless Bluetooth;或完全关机再开;或「重置蓝牙电台」 |
| 刚开机没声音 | 声卡比程序晚就绪 | 等 5~10 秒自动接上 |
| 客户端莫名消失 | 计划任务只在登录时跑一次 | 点「一键优化」重建带 5 分钟自检的任务 |
| 装声卡报 `Unknown Error 1072` | 服务停在"待删除" | 重启再装;不行就管理员运行 `vbcable\VBCABLE_Setup_x64.exe` |

### 5.11 卸载

1. 界面「设置 → 清理/卸载」→「推荐清理」（断自启 + 清 frida 残留 + 删依赖）。
2. 直接删整个程序目录（纯绿色，不写系统目录）。
3. VB-CABLE 单独卸：清理清单里勾选（默认不勾，OBS/变声器可能也在用）→ UAC → 官方卸载器点 Remove Driver → 重启。**官方卸载器卸不干净**，残留会重启自动装回，彻底删要管理员执行：

```bat
pnputil /enum-drivers            :: 找 Original Name: vbmmecable64_win10.inf 对应的 oemNNN.inf
pnputil /delete-driver oemNNN.inf /uninstall /force
```

---

## 6. macOS 详细步骤（Remote Buddy）

仓库：https://github.com/zfdang/remote-buddy （原 voice-input-buddy），官网 remote.zfdang.com，GPL-3.0，macOS 14+（Apple Silicon / Intel）。

1. Releases 下载 `Remote_Buddy_*_macOS_arm64.pkg`（Intel 选 `_intel.pkg`），一个包含 App + 虚拟麦克风驱动。**安装包未经 Apple 公证**，被拦时右键打开或到隐私设置放行;安装要管理员授权，首次会短暂中断音频。
2. 打开 `/Applications/Remote Buddy.app`，按向导授予**蓝牙、输入监控、辅助功能**权限。
3. 配对遥控器（返回+主页），连接、测按键。
4. **G9N9N 过向导按键检测要用双键**：先同时按 **OK+上** 松开，再 **返回+上** 松开（单键报文被 macOS 内核丢弃，见下）。
5. 输入工具里选 **Remote Buddy Mic** 虚拟麦克风，在「输入法集成」配语音快捷键并测试。支持：微信输入法、豆包输入法、网易叭哥说、Typeless、Voice Buddy（本地离线）、macOS 原生听写（按两下 🌐 键）、本地 Whisper 等。
6. 可选「应用集成」：微信、Antigravity（Agent 桌面应用，不含 IDE）、ChatGPT、Claude、WorkBuddy——自动聚焦对话输入框再触发语音。
7. 日常：按住语音键说话，松手结束，文字落在光标处。

**G9N9N 在 macOS 上的硬限制**（官方抓包结论，2026-11-14 更新）：

- 语音完全可用（ATVV 独立通道，16kHz IMA-ADPCM），但**必须全程按住**。
- **普通单键映射不支持**：遥控器 HID 描述符声明每报告 2 字节，实际单键只发 1 字节，macOS 内核直接丢弃，应用层拿不到，软件无法修复。
- 实验性替代：开启自定义按键且应用独占设备时，**短按 OK+任意方向键 = 一次 Enter**。尽量短按，长按可能重复触发（遥控器不发松开报文）。
- 想要完整按键映射，macOS 上换小米蓝牙遥控器 2 Pro 或 T1 飞鼠遥控器（Remote Buddy 支持）。

卸载：Releases 下 `Remote_Buddy_Uninstaller_*_macOS_universal.pkg`，默认删 App+驱动+用户数据（可取消勾选保留设置）。

## 7. Linux 简版（ATVVoice）

仓库：https://github.com/b0o/ATVVoice ，MIT，G9N9N 已验证。需要 BlueZ + PipeWire。

```bash
# 1) 配对（返回+主页进配对模式）
bluetoothctl
> scan on
> pair AA:BB:CC:DD:EE:FF
> trust AA:BB:CC:DD:EE:FF

# 2) 安装（Debian/Ubuntu 为例，也可 Fedora COPR / Nix / cargo）
sudo dpkg -i atvvoice_*_amd64.deb

# 3) 启动 systemd 用户服务（自动找第一个 ATVV 设备）
systemctl --user enable --now atvvoice
```

- 遥控器以 BLE 设备名出现在 PipeWire/PulseAudio 输入设备里，在听写工具/输入法里选它做麦克风。
- 推荐参数：`atvvoice -d AA:BB:CC:DD:EE:FF --mic-on-demand --frame-timeout 5`（有客户端连接才开麦）。
- 默认每 10 秒发 keepalive，绕过遥控器 15~60 秒硬件音频超时，可长说不限次;`--keep-alive 0` 关闭。
- 可用 D-Bus 把 `MicToggle` 绑到全局快捷键，实现"按一下开始/再按结束"（弥补遥控器必须按住的问题）：

```bash
busctl --user call org.atvvoice.g9n9n /org/atvvoice/Daemon org.atvvoice.Daemon MicToggle
```

（实例名按设备名变化，用 `busctl --user list | grep atvvoice` 查。）

## 8. 通用技巧与隐私

- **隐私分两层**：桥接工具本身不录音、不写盘、不上传（VibeMote 无埋点;Remote Buddy 零音频保留、零遥测）。但**识别那层**——微信/豆包/千问等输入法的语音识别可能走云端。涉密代码选本地离线方案（本地 Whisper、Voice Buddy、macOS 离线听写）。
- 说话带上下文："在 xxx 文件里，把 yyy 改成 zzz，改完跑测试"，比打字时代更要把验收标准说出口。
- 常用 prompt 模板做成宏/常用语，一键上屏。
- 遥控器只允许一个客户端连接;换工具前先退掉旧的。
- 长期不用拔电池;休眠后按任意键唤醒。
- 批准键（Enter）握在手里之前，先想清楚 Agent 正在请求什么——遥控器让"同意"变得太容易，这是它最大的双刃剑。

## 9. 参考链接

- VibeMote（Windows）：https://github.com/Tilkmilk/vibe-mote · 下载 https://github.com/Tilkmilk/vibe-mote/releases/latest
- Remote Buddy（macOS）：https://github.com/zfdang/remote-buddy · 官网 https://remote.zfdang.com
- G9N9N macOS 兼容性报告：https://github.com/zfdang/remote-buddy/blob/main/docs/g9n9n-compatibility.md
- ATVVoice（Linux）：https://github.com/b0o/ATVVoice
- 玩法来源文章：《Vibe Coding 时代，如何用几十元蓝牙遥控器重构与 AI 沟通》 https://post.smzdm.com/p/a26zxlg7/
- 小米遥控器同类玩法报道：https://www.jiemian.com/article/15256584.html