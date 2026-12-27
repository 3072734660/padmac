# iPad 重启后恢复与永久化报告（2026-12-27）

设备：iPad13,5（A15）/ iPadOS 16.3.1（20D67）/ Ventura 13.4 用户态 / Dopamine rootless。
时间均为设备本地 Asia/Shanghai。调查从 17:44 开始，最终验收在 18:45 左右。

## 1. 最终可用状态

| 项目 | 最终状态与实测 |
|---|---|
| DSH / DeepSeek Harness | `com.macpad.dsh-web` 作业 PID 50194，Node 服务 PID 50220，17:50 起持续存活；WebClip 的当前 token URL 已由 `macws-webclip sync` 刷新；用该 token 登录后本地页面 HTTP **200**、标题 `DeepSeek Harness`（43522 字节）；未认证访问 401 是正常的。 |
| ChatGPT 桌面版 | 最终主进程 **PID 547**，父进程为 hostd（17040），由 macPad 真实 Dock 指针点击经 `launch-path accepted -> launch-app window-ready` 启动；日志显示已登录 **wjh**，主界面“今天想聊点什么？”正常显示，模型标签 6.3 Astra 轻度。最终截图 `round150_final.png`。 |
| Unlimited / codex-unlimit | 网关在 `127.0.0.1:8787`，最终 PID 97966；HTTP `/healthz`：`ok:true, authenticated:true, planType:plus`；`/v1/models` HTTP 200（74168 字节）；通过最终实例真实 `POST /v1/chat/completions`：HTTP 200，返回 `OK`，model `gpt-6.3-astra`，usage 15 tokens，`lastTurn.backendModel=gpt-6.3-astra / effort=ultra / source=room_messages`。网关源码是磁盘上已有的漏字修复版，重启后由源码冷启动，不再依赖 inspector 热替换。 |
| 网络 | 最终开启 Clash Mi VPN（`clashmiService` PID 53903）；从 iPad 访问 `https://chatgpt.com/cdn-cgi/trace` HTTP 200；本地代理 `127.0.0.1:7890` 对同地址 HTTP 200。最初 VPN 未连接，是 ChatGPT 卡加载/超时的直接触发条件。 |
| 内存 | 最终 `kern.memorystatus_level` 约 49–50；干净新聊天启动约 1 分钟后 ChatGPT GPU helper 约 156 MB；最终的 Dot 原始协议文本视图曾让 GPU helper 从约 157 MB 升到约 337 MB，已正常关闭该测试实例并从 Dock 重开，切回新聊天。 |

最终截图/证据均在本目录：`round150_final.png`（ChatGPT 最终）、`round112_unlimit_ui.png`
（VS Code Simple Browser 实际收到并显示 Codex Unlimit；该页的 “Paused due to Notification”
是 VS Code 的通知权限遮罩，所以最后改用无此遮罩的原生 Safari）、`round118_gateway_real_turn.txt`、
`round133_final_acceptance.txt`、`round132_keychain_final.txt`、`round077_cua_test.txt`、
`round090_cmake_full.out`、`round049_mlx_check.txt`/`round066_mlx_retest.txt`。

## 2. 设备为什么重启：上一次是内核 panic，不是 DSH 热补丁或普通用户重启

当前内核启动时间 `kern.boottime = Sat Dec 26 18:01:13 2026 +0800`（uptime 约 23:44）。
`/var/mobile/Library/Logs/CrashReporter/` 同时保留了：

- `panic-full-2026-12-26-180125.000.ips`（704419 字节，bug_type 210）：
  - `panic(cpu 6 caller 0xfffffe002bca6064): Invalid/destroyed mutex ... @lock_mtx.c:203`
  - `Debugger message: panic`；`Panicked task ... kernel_task`；CPU6 为 panic 核。
  - `Compressor Info: 125% of compressed pages limit (BAD)`；`memoryStatus.memoryPressure = true`。
- `ResetCounter-2026-12-26-180126.ips`：Reset count 1、Boot failure count 0、Boot stage 0x0。
- 首次启动失败/panic 后固件重启，当前 boot session UUID `6654E7FF-4FE6-4FAA-BD70-FD2D302FEDE1`。

panic 快照的 `processByPid` 给出了关键异常：

- `pid 36209, procname "Codex (Aperitif)", residentMemoryBytes 23,712,861,376`
  ≈ **22.09 GiB**；同一设备 `hw.memsize=16,487,071,744`（约 15.36 GiB）。该进程线程名有
  `CrGpuMain`、`VizCompositorThread`、`ThreadPoolPresentationWorker`、`CVDisplayLink`，
  证明它是 ChatGPT/Chromium 的 **GPU 进程**，不是 DSH 的 Node。
- 同时 `node pid92674` RSS≈1.55 GiB；ChatGPT 主进程 pid35858≈233.8 MiB；当时主进程附近还有
  多个 Codex helper/renderer。快照共 156 个进程，kernel_task 470 线程。
- `memoryStatus`：compressorSize 212983 页 ×16 KiB≈**3.49 GB（去重前页数）**；
  free 66433 页≈1.09 GB；active 321327 页≈5.26 GB；wired 136773 页≈2.24 GB；
  内存压力标志 true。

结论边界：**内核直接异常是 `lock_mtx.c:203` 的 invalid/destroyed mutex；最有力的触发背景
是极端内存压力，且最大异常贡献者是 ChatGPT 的 GPU helper 占用 22.09 GiB。**
panic 快照没有内核符号，无法仅凭该报告把具体锁 bug 指到某个符号；不能证明硬件故障，也不能
说 DSH 热补丁直接导致。可执行的风险控制是：开启泄漏修复后的干净网关、不要把含巨量原始协议
文本的 Dot 历史长期留在前台、避免 ChatGPT/VS Code 多实例、长时间运行监测 ChatGPT GPU helper RSS。
本次没有擅自再加自动杀 ChatGPT 的内存看门狗（阈值/误伤风险未验证）；这是剩余风险。

## 3. 三个应用/服务的重启问题

### 3.1 DSH 崩溃循环 `status=133`

- `autosignd --probe` 返回 0，且日志在每次重试时都成功签名 Node，证明旧文档里“autosignd 未就绪”
  不是本次原因。
- 复现：从 `run_bash` 直接用普通 Node 启动 `-e`，在 V8 初始化即
  `Fatal process out of memory: Failed to reserve virtual memory for CodeRange`、SIGTRAP(133)。
- 仅给 Node 加 `MACWS_JIT_MPROTECT_COMPAT=1`（libmachook 的 W^X 兼容 mmap/protect 适配）
  即正常输出 `NODE_OK...`；正常 V8 JIT 对网关的 WebAssembly/fetch 必需，不能以 `--jitless` 替代。
- DSH 的 launchd 作业原来没有该环境；它是靠此前某次会话/父进程临时环境跑起来的，冷启动丢失。
- 已修：`/var/jb/Library/LaunchDaemons/com.macpad.dsh-web.plist` 的 `EnvironmentVariables`
  加入 `MACWS_JIT_MPROTECT_COMPAT=1`（新 SHA-256 `373d73e0…27c3c9`，原 `34bec912…5329` 备份在
  `/var/jb/var/mobile/macpad_rebootfix_20261227/backup/com.macpad.dsh-web.plist.before-r008`）。
  只 unload/load 此作业；8 秒内 50194/50220 起来，约 17:50:02 日志 `server ready; refreshing icon`。

### 3.2 ChatGPT 打开报错/卡住

- 首次重启后直接症状是雪白窗口/加载 logo 长时间不结束；Codex 数据库 `logs_2.sqlite` 实际已创建，
  `CODEX_CA_CERTIFICATE` 128 roots 正常加载、stdio/websocket 初始化成功，但请求
  `chatgpt.com/backend-api/...` 超时；Chromium 日志 `handshake failed ... -101`。
- 独立网络对照：iPad 直连 DNS 给 `chatgpt.com` 错地址；从 Windows 的 `192.168.10.3:7897`
  代理访问 HTTP 200；iPad 上的 Clash Mi 当时只有 App PID41386、无 `clashmiService`。
- 用户重新打开代理后，`clashmiService` PID53903 出现，iPad 直连与本地代理均 HTTP 200；同一
  ChatGPT 进程随后自行恢复，显示 wjh 已登录的主界面。**不是要再登录一次**；Safari 的“网址无效”
  是已消费的旧 OAuth 回调链接。
- 之后为了验证 Unlimited 路由，把 hostd 实际使用的 profile
  `/var/mnt/rootfs/private/var/jb/var/root/.codex/config.toml` 顶层补入
  `openai_base_url="http://127.0.0.1:8787/v1"`、`model_provider="openai"`（备份 `config.toml.hostd.before-r104`）。
  hostd 启动后其 `models_cache.json` 于 18:28:28 刷新出 15 个模型，证明 Codex 子进程已读取新的配置并刷新目录。
- 最终 PID547 由 Dock 点击经 hostd 正常启动，界面已加载、无弹窗、无新崩溃；已切回干净“新聊天”。
  本次为测试启动过的进程 51184/95192/98859 均由我们 TERM，不是用户原有会话；当前只留 PID547。
- **重要修正**：旧 `start-chatgpt.sh` 直接 spawn Electron；本次用它试启 PID99864，18:42:06 在
  `open-in` 线程 `node::worker::Worker::Run -> v8::Isolate::Initialize` EXC_BAD_ACCESS@0x4bf 崩
  （`ChatGPT-2026-12-27-184206.ips`）。这是旧临时直接的启动路径的剩余问题；已将
  `/private/var/root/Desktop/chatgpt/start-chatgpt.sh` 改为委托
  `/usr/local/bin/macws_control_probe launch-path '/Applications/ChatGPT.app'`（与真实 Dock 点击同路径）。
  在 PID547 存活时实测新脚本返回 `ok=yes launched-pid=547 message=...正在打开现有窗口`，PID 不变、rc=0。
  旧脚本备份 `.../backup/start-chatgpt.sh.direct-spawn.before-r151`。不要再用旧的直接 spawn 方式。

### 3.3 Unlimited 就是 DSH 工作区 `chatgpt` 里的 codex-unlimit，不是独立 App

- 在 DSH 压缩会话中只有 `session-d9e29967…` 的最终标题是
  “排查 macOS 上 Codex-Unlimit 与 ChatGPT 运行问题”；该工作区路径
  `/private/var/root/Desktop/chatgpt`，之前会话的最终报告明确说：17:15 的修复通过 Node inspector
  **热替换运行中 PID53514 的 `_finalizeOutput`**，并声称普通 Node 已不能新起、网关只能一直开着。
  这些只存在于进程内存/临时环境的修复在重启后消失或不再适用。
- 已检查磁盘：`codex-unlimit/lib/dot-client.mjs` 仍有 `LEAKED_TOOL_CALL_UNPARSED`、任意 nonce 重试、
  `toolChoice="none"` 回退等源码改动；`prompt-protocol.mjs` 与 `.leakfix.mjs` 哈希一致；所以正常
  冷启动就会加载磁盘源码版，不再需要 inspector 热补丁（没有重新启用9229 inspector）。
- **永久网关**：新 launchd daemon `/var/jb/Library/LaunchDaemons/com.macpad.codex-unlimit.plist`
  （SHA-256 `c3ee4126…ce3ec`）→ host 侧 `/var/jb/usr/macOS/bin/macpad_codex_unlimit_boot.sh`
  （`8977c494…8f8c`），等待 rootfs Node/项目就绪后经 `launchdchrootexec` 运行项目启动器。RunAtLoad，
  KeepAlive 仅异常退出重启，Throttle 30s。测试不是只看“已健康”：unload 作业、用项目 stop 脚本停网关、
  确认 healthz 000，再 `launchctl load`，**无手工导出环境、无手工 node**，launchd 路径在数秒内起
  PID97966，healthz `ok:true auth:true plan:plus`。这次测试也实际抓到并修掉了两个 launchd 环境坑：
  PATH 缺 `/usr/local/bin`、HOME 被设为 `/Users/root` 导致 `auth_file_missing`；最终脚本自己固定
  `PATH=/usr/local/bin:...`、`HOME=/private/var/root`、JIT 两个兼容变量，wrapper 也固定 HOME。
  PID94925/97715 是这两次中间测试产生的旧实例，已确认只清理这些我们启动的 PID；当前仅97966。
- 旧 `start-codex-unlimit.sh` 的“只能等 VM 恢复或重启、不要用 jitless”注释已由实测替代：正常 JIT +
  正确环境可用；脚本自包含导出 `MACWS_JIT_MPROTECT_COMPAT=1`、`MACWS_JIT_FAULT_WRITE_COMPAT=1`；
  stop 同理。不要对网关使用 `--jitless`。
- **如何打开**：网关是普通本地 Web UI `http://127.0.0.1:8787/`（HTTP200，`<title>Codex Unlimit`）。
  最省资源：iPad 原生 Safari 打开该 URL，已用 `/var/jb/usr/bin/uiopen --bundleid com.apple.mobilesafari --url ...`
  打开并留在 Safari（loopback 与 macPad 共用）。原 `open-codex-unlimit-ui.sh` 首次调用时因 VS Code
  冷启动>30s，hostd 的30s等待先超时返回 ok=no；等窗口出现后重跑成功，18:31:19 日志
  `open-web-url ... result=simple-browser-accepted`、截图确实显示 Codex Unlimit（有 VS Code 通知遮罩）。
  已把脚本改成最多6次重试，之后热启动一次成功。测试结束后 TERM 了这次额外启动的 VSCode
  （PID96349，hostd 在18:33:20确认退出），不要长期留两套重渲染器；现在只保留原生 Safari。
- 验收之后只留下网关与页面，没有再发真实补全。**端到端验证的副作用**：直接调 `/v1/chat/completions`
  的15-token真实请求会写入同一 Dot room，原生 ChatGPT 的 Dot 视图确实显示出了原始协议/摘要文本；
  所以最终已点击 ChatGPT“新聊天”清除显示并保留干净界面。以后用 `/healthz`、`/v1/models` 做健康检查，
  不要把真实补全当无副作用探测；根目录里既有泄漏会话历史没有删除。

## 4. 把之前的临时方案改为持久/更好的方案

### 4.1 Python：所有入口曾指向 `/private/tmp/macpad-python.KQV8LeXw/...`

重启后 `python`、`python3`、venv 的 python3.13、`/Library/Frameworks/Python.framework` 都是
悬空链接，`pyvenv.cfg` 的 home/executable 也指向该临时目录，导致 DSH `llm` 工作区 MLX venv
完全不可用。真正的解释器还有一份保存在 Desktop 的 `stellaros-tools/macpad-python/expanded`。

- 已把提取出的 Python Framework **复制**到系统持久路径
  `/opt/local/libexec/padmac-python-3.13`（约186MB；原 Desktop 副本未删）。
- `/Library/Frameworks/Python.framework`、`/usr/local/bin/python{,3}`、venv `bin/python3.13`
  四个链接全部重指向系统路径；`venv/pyvenv.cfg` 的 home/executable 同步更新。
- 复制件由项目 `sign_installed.sh` 验证/恢复信任 124 项；实测 `python --version=3.13.12`、venv 正常。
- 备份：`.../backup/python-temporary-links.before-r057.txt`、`pyvenv.cfg.before-r057`、本目录
  `pyvenv.cfg.before`、`pyvenv.cfg.candidate`。

### 4.2 Apple CommandLineTools、cc/c++、CMake、LLVM ar、Perl、Ruby、venv 本机扩展

- 原 `/Library/Developer/CommandLineTools` 是空占位，真实3.2GB工具链散放在 Desktop
  `stellaros-tools/CommandLineTools`；`/usr/local/bin/clang{,++}`、git 全悬空，CMake/Perl/Ruby/
  llvm-ar 在 trustcache 丢失后被 AMFI 杀 rc137。numpy/torch 的 `.so` `code signature invalid`。
- 已复制完整 CLT 到 `/opt/local/libexec/padmac-commandlinetools-14.0.3`；空占位改名为
  `CommandLineTools.empty-before-r086`，原路径改为指向持久副本的符号链接。
- `sign_installed.sh` 对持久 `/opt/local` 恢复信任170项、venv恢复35项、CLT恢复214个 Mach-O；
  **已把 `/opt/local` 与 `/private/var/root/Desktop/llm-tools/venv` 加入 `macos_gui.sh`
  冷启动 sign_installed 循环，并对 CLT/Python/venv 做只恢复信任、不杀 GUI 的 trust 入口。**
  这是闭包恢复，不是每次改签所有文件；首次扫描会花几十秒（实测完整 `macos_gui.sh trust` 约77s）。
- 旧的 `/usr/local/bin/cc`、`c++` 是 `#!/bin/sh` 脚本；重启后直接 exec 被拒 `bad interpreter:
  Operation not permitted`，即使解释器/目标已可用。已改为很小的已签名 Mach-O driver
  `/opt/local/libexec/padmac-toolchain-wrappers/driver`（源码 `macpad_cc_driver.c`），按 argv[0]
  分派 CLT c/c++，并在无 SDKROOT 时给默认 `/Library/Developer/CommandLineTools/SDKs/MacOSX.sdk`；
  `/usr/local/bin/cc`、`c++` 为指向它的符号链接。旧脚本备份 `.../backup/cc.shebang-wrapper...` 等。
- 真实验收（无手设 CC/CXX/SDKROOT）：`cc --version`/`c++ --version`=Apple clang 14.0.3；
  C/C++ 分别编译、链接、运行成功；`cmake 3.31.6 -G Ninja` configure7.0s、构建静态库+可执行成功，
  输出 `padmac cmake toolchain smoke 42`；ninja1.13、LLVM ar/ranlib18.1.8、Perl、Ruby3.3、git2.39.2
  全部 rc0；venv Python `import numpy 2.5.5`、`torch 2.6.0`、PIL13、mlx.core0.29.3 均成功。
  证据 `round089_install_driver.txt`、`round090_cmake_full.out`、`round084_tools_full.out`。

### 4.3 MLX GPU（既有修复的复发验证）

`macos_gui.sh` 已有 MLX GPU 两枚 CDHash 恢复逻辑。信任修复后用 venv 默认环境（无 PYTHONPATH）
重跑原 smoke：`mlx_file=/private/var/root/Desktop/llm-tools/mlxlib_metal_jit/mlx/core...so`，
version0.29.3、default Device(gpu,0)、metal_available True、device_info arch applegpu_g13g、
device_name Apple M1；f32/f16 matmul、exp、sum、norm、nn_linear forward/backward 六项 PASS，
`RESULT [...True...] GPU_SMOKE_OK`（`round066_mlx_retest.txt`）。

### 4.4 DSH CUA：TCC 信任/daemon 原来只手工注入

- 原启动脚本没有恢复 `tccd_cua13` 两片和 arm64e attribution shim 的信任，也没显式启动
  `com.apple.tccd.system`；重启后缺失3个 CDHash、job不在。
- `macos_gui.sh` 新增 `restore_dsh_runtime_trust()`（只对固定 `/usr/local/lib/tccd_cua13` 与
  `/usr/local/lib/tcc_resp_shim_arm64e.dylib` 三枚已知 CDHash：5fb533…96ace、8b72bf…90857、
  7555c6…fc56 调 `jbctl trustcache add`，并核对 info）；在 `ensure_chroot_works` 自动调用，
  `trust` 命令也调用。启动 WindowServer 后显式 load/kickstart tccd.system。
- 实测 TCCD PID63533 存活；用已安装的 DSH patched helper 一份新进程（不改原文件，PID63962，
  测试 runtime `/private/tmp/rebootfix-cua`）重放 getCapabilities：`accessibility:true,
  screenRecording:true, sessionLocked:false`；客户端断开后 helper 自动退出。日志显示 tccd shim
  `loaded in pid63533`、audit token→fake identity 生效。

### 4.5 Keychain / Ventura securityd：启动后无法解锁，且 daemon 会中途崩

- 重启后旧自动解锁 job 每30秒 rc206；实测原 `securityd` Mach 服务未运行，手工
  `launchctl kickstart system/com.macwsguide.securityd` 后立即先 rc152，随后自动解锁 job
  18:08:29 成功 `ready ... no-timeout`，之后 `security show-keychain-info` rc0。
- 因此 `macos_gui.sh` 在 load securityd 之后新增显式
  `launchctl kickstart system/com.macwsguide.securityd`（原仅 load 对已加载未运行不生效）。
- 验证过程中 VSCode 首次启动时 guest securityd PID60327 于18:29:57 SIGABRT 崩（报告
  `securityd-2026-12-27-182957.ips`），旧 monitor 随后又只能 rc206；说明只加一次 kickstart 仍会被
  中途崩溃打回。将 `/var/jb/usr/macOS/LaunchDaemons/com.macwsguide.securityd.plist` 增加
  `<key>KeepAlive</key><true/>`（新 XML 副本 `com.macwsguide.securityd.keepalive.plist`，原二进制备份
  `.../backup/com.macwsguide.securityd.plist.before-keepalive-r129`），unload/load 后未手工 kickstart
  即自动运行 PID98289；主动 SIGKILL 该 guest PID 做恢复测试，launchd 自动重启 PID98476、runs=2；
  18:37:16 monitor 再次 `ready ... no-timeout`，fresh chroot `show-keychain-info` rc0。
- 未动 host 的 `/usr/libexec/securityd`（只操作 chroot `/usr/sbin/securityd` 服务及其 guest PID）。
  Keychain 的旧“此电脑/Local Work executor”兼容层仍不等同真 macOS Aqua 安全会话；本次确认
  securityd/keychain 自动解锁链恢复，不宣称 macOS14-only Dot Computer Use helper 已修好。

### 4.6 ChatGPT 应用二进制旧补丁

前一轮 DSH 对 `/Applications/ChatGPT.app` 的兼容补丁在磁盘上仍存在（app.asar eBR条件、Info.plist
asar hash、Codex Framework `__asar_integrity` used=0 后重签及电脑使用 helper 的部分试验），重启后
trustcache 丢失但 autosignd 在该 app 正常 exec 时重新接纳了当前有签名的 main/framework；最终 PID547
成功显示即实测。旧临时直接启动脚本已替换为 hostd路径；app.asar 的更新覆盖风险属于未来升级，不在
本轮重装更新。原版备份仍在工作区 backups，未改。

## 5. 冷启动恢复脚本与测试

最终 `/var/jb/usr/macOS/bin/macos_gui.sh` SHA-256
`a5c7cd6a415e5ff8426cd710d3ce3209ba16fc13f6d02c9e337610019be35f8f`，
`bash -n` rc0，备份 `.../backup/macos_gui.sh.before-r091`（原1537…）。
修改仅在：
1. `ensure_chroot_works`：恢复 TCC 三枚 hash；user_tree 循环追加 `/opt/local` 和 venv（因此包含
   新 Python、CLT、CMake、ar、Perl、Ruby、venv 本机 `.so`）；
2. start_macos：load securityd 后明确 kickstart，然后 keychain-unlock；对 tccd plist load+kickstart；
3. `trust)` 非破坏修复入口：额外恢复上述 TCC hash 和两个 DSH toolchain 路径的信任。

已实际执行 `macos_gui.sh trust` rc0、输出
`Cold-boot trust closure ready ...`、`DSH runtime compatibility trust restored (...)`；
18:19:32→18:20:49约77s完成（大量文件校验），全程未重启 GUI。
另实测：停掉网关后仅 `launchctl load` 新作业自动拉起并认证；SIGKILL guest securityd后自动重启并
重新解锁；TCC helper getCapabilities true；所有 Python/构建工具/MLX 恢复。**没有再主动重启或
respring 设备**（延续用户此前约束，且避免中断真机）；已有重启后冷启的实际恢复、持久文件、
launchd 作业已加载与故障恢复演练为证，下一次自然重启仍应复查 `dsh-web`、`/healthz`、
`securityd`、TCC helper。

## 6. 备份与回滚

- 设备备份总目录：`/var/jb/var/mobile/macpad_rebootfix_20261227/backup/`（原 dsh plist、
  macos_gui r070/r091、Python链接清单及venv cfg、cc/c++脚本、securityd原plist、
  start/stop-codex-unlimit、open-ui、HOSTD config、start-chatgpt direct-spawn版等）。
- 项目内新装内容没有删除用户原目录：Desktop `stellaros-tools` 两份提取物、原 rootfs
  `/opt/local`、原 `/private/var/root/.codex` 皆保留。CLT空占位改名保留。
- 文本报告/补丁副本在本目录：`com.macpad.dsh-web.plist`、`com.macpad.codex-unlimit.plist`、
  `macpad_codex_unlimit_boot.sh`、`macpad_cc_driver.c`、`com.macwsguide.securityd.keepalive.plist`、
  `pyvenv.cfg.candidate`、`device_macos_gui.installed.sh` 与 before、已修改的四个 chatgpt 脚本。
- 本地证据中一次性 DSH WebClip token、cookie 已脱敏；未把 auth.json/密码写进报告或本目录的提交。

## 7. 19:00–19:12 追加：Unlimited 主屏幕应用与 Dot「此电脑」连接

### 7.1 中间方案：WebClip 主屏幕入口（最终已被第8节的真正原生应用取代并移除）

- 使用 macPad 自带的原生 `UIWebClip` 工具安装，不需要重启 SpringBoard：
  `/var/jb/usr/macOS/bin/macws-webclip create macpad-app-com.macpad.codex-unlimit 'Codex Unlimit' 'http://127.0.0.1:8787/' <icon.png>`。
  返回 `create macpad-app-com.macpad.codex-unlimit ok=1`。
- 新应用元数据在 `/var/mobile/Library/WebClips/macpad-app-com.macpad.codex-unlimit.webclip/Info.plist`：
  `Title=Codex Unlimit`、`URL=http://127.0.0.1:8787/`、`IconIsScreenShotBased=False`；
  图标已由 macOS WebClip 服务写成该目录的 `icon.png`（130819字节）。
  再执行 `macws-webclip sync` 输出 `kept=1 removed=0 refreshed=0`，应用目录仍保留，未被 DSH 的同步清理。
- 图标本地源文件 `codex-unlimit-app-icon.png`（512×512，SHA-256
  `716cdea0f8cfad65df6a2499caae4c6c7a0189e33f8a3fa1718044279571733b`）及可复现生成脚本
  `make_codex_unlimit_icon.py` 已保存；这是本次自绘的深墨绿→青绿渐变、∞ 与金色光点图标，不使用用户数据。
- 入口仍是本机网关 `http://127.0.0.1:8787/`，由 `com.macpad.codex-unlimit` 开机自启；此中间方案只是
  WebClip 外壳，所以以后正常打开仍取决于网关和网络（网关本身本地可用，模型请求仍需代理）。
  第一次尝试的临时 id `com.macpad.codex-unlimit` 已被 `macws-webclip remove ... ok=1` 移除，只留下正式 id。
  19:30 用户明确希望它出现在“应用程序”中后，已用 `macws-webclip remove macpad-app-com.macpad.codex-unlimit`
  移除这个 WebClip（ok=1），改装真正的原生 `.app`；当前 `/var/mobile/Library/WebClips` 只剩 DSH。以下7.1
  仅保留为中间过程，最终状态看第8节。

### 7.2 “设备 → 此电脑 连接不可用”的根因与修复

**直接根因（第一层）已证实并修复：Electron 的 Local Work executor 在启动前被 Keychain 拦住。**

- 最终主进程启动日志中，`tpp-local-executor` 连续24次 `startup failed ... 没有可用的钥匙串。你可能需要重新启动电脑。`。
  同一时刻 Chromium 记录 `keychain_password_mac.mm:114 Keychain lookup failed ... -25291 errKCNotAvailable`。
- 反查 `app.asar` 的 `.vite/build/early-bootstrap-601-123723b3f74b8be0.js`：Local Work executor 初始化先经
  `remote-control-device-key.node` 的 `getOrCreateMacInstallationId` 保存安装 UUID。该 addon 的导入表只有
  现代 `SecItemAdd/CopyMatching/Delete`，在当前 iPadOS host + Ventura chroot 返回 errSecNotAvailable。
  普通 `/usr/bin/security` 的旧 login keychain 查询/解锁可用（前面已修 `securityd`），但这不能替代该 modern
  keychain API；因此只让 `security show-keychain-info` 返回0并未让 Local Work executor 启动。
- 采用最小 asar 补丁：仅把 JS 包装方法 `getOrCreateMacInstallationId(e,t)` 改为尝试原生调用；
  仅当它同步抛错或返回的 promise 拒绝时，返回调用者原本就提供的文件持久化 UUID `t`。原生成功路径、
  其他 Keychain 功能、设备签名密钥、账号凭据均未改。补丁保持替换字节数168完全相同，独立脚本
  `patch_app_asar_local_executor.py`；已做 `node --check`。
- Electron AsarIntegrity 同时校验每个 packed 文件的 SHA-256/4MiB blocks 和 Info.plist 中 header 哈希：
  最终 `.vite/build/early-bootstrap-...js` hash `3736889c…67b31e`；header SHA-256
  `3388b1fb743c098860bcddf53beef2288227727ef7a2681b895988d5414590df`，
  已写入 `ChatGPT.app/Contents/Info.plist` 的 `ElectronAsarIntegrity["Resources/app.asar"]`。
  最终 `Resources/app.asar` SHA-256 `3ec42eae5649318f4336379f48d035cb3f671bf61035b524e02a23cfbf57fa61`，
  文件长度仍29406960；旧的已验证 archive `0d1bfb21…12f7a` 备份在设备
  `.../backup/app.asar.before-local-executor-r164`，旧 Info 备份
  `.../backup/Info.plist.before-local-executor-r168`。
- 重开 ChatGPT 后实际日志：`Starting Local Work executor attempt=1` →
  `Local Work executor spawned; awaiting rendezvous attempt=1` →
  `executor_app_tools_registration appToolsIncluded=true inventoryReported=true` →
  `Local Work executor connected to rendezvous attempt=1 connectionAttempt=1 requestId=req_…`；
  `event=episode_finished outcome=recovered`，后续每60秒 sample 都持续 connected。原先不断重启的失败循环消失。
- 安装 ID 已实际落到持久文件（Final home profile）：
  `~/Library/Application Support/Codex/.codex-tpp-local-executor-installation-id.profile` 与 legacy 文件，
  各37字节 UUID；无密钥/令牌内容写入报告。

**界面实测：**在 ChatGPT 进入 Dot → 右侧「自定义」→「设备」，修正前（18:38截图 `round133_chatgpt_final.png`）
显示「此电脑 连接不可用」。修复并重开后（`round186_devices.png`）出现带**绿色状态点**的
`my-wjh-ipadpro / 此电脑 · 无访问权限`，原不可用提示已消失；19:05 点击这一行的权限开关，
`round205_devices_allowed.png` 明确显示 **`此电脑 · 已允许访问`、蓝色开关开启、绿点在线**。
同一弹窗仍有旧的灰色第二注册项和离线 `My-wjh-laptop`，本次未改/未删除旧项。当前界面就停在该设备页。

**仍存在的下层限制（不能误报为完整 UI 自动化）：**本地执行器已连接，但同次启动的旧式 managed
Computer Use helper `SkyComputerUseService` PID5804 在载入时仍因 Ventura缺少新系统 API 失败。
本次已将原有 `libswiftObservation.dylib` 兼容 stub 的 CDHash
`91c0e330a2e0d49c16465a59fb151ed1bdf76f64` 重新纳入 trustcache，使错误从缺 Observation 推进到
`Symbol not found: _$s10Foundation14PredicateErrorV12invalidInputACvgZ`。用 LIEF 读取 helper 的4714个导入，
并对实际运行库做 dlsym 检查，仍有约250个导出无法解析：Foundation14 Predicate/Expression 114项、
SwiftUI新视觉/动画/状态 API 34项，以及 Swift 运行时的新版并发/128位整数等（前一轮记录为“116个”是
当时仅枚举到 Foundation 这一层，不是全部）。Ventura 13.4 没有这些新框架接口，不能用已有兼容层安全假装实现。
因此本次**确实修复了用户指出的“此电脑连接不可用”并授予访问权限**，但不能保证让 Dot 真正操控 macOS
应用界面的旧式 Computer Use 能完成点击/输入；这条 macOS14+ helper 的工具能力仍有上述限制。
可做本地文件/代码类工作的 Local Work executor 与连接状态已恢复，复测应区分这两层。

### 7.3 冷启动持久性更新

`/var/jb/usr/macOS/bin/macos_gui.sh` 再更新，SHA-256
`d88f89f296566d0f4a055c7e498e3e05689b7a9a1a4f0c91b998f69e491253f5`（备份
`.../backup/macos_gui.sh.before-r206`）。在 `restore_dsh_runtime_trust()` 末尾，当上述 Swift stub 存在时，
额外把其固定 CDHash `91c0e330…f64` 加回 trustcache；它不影响“已允许访问”所需的 Local executor，只负责
让可选 helper 走到上述 SDK 缺口。已 `bash -n` rc0，并真实运行
`sudo /var/jb/bin/bash /var/jb/usr/macOS/bin/macos_gui.sh trust`，19:11:14→19:12:31 rc0，
仍有 `DSH runtime compatibility trust restored`。此操作非破坏性，未重启 GUI；当时 ChatGPT5491、网关97966、
DSH50220、TCC63533、securityd98476 均继续存活。

## 8. 19:20–19:31 最终应用化：Unlimited 是原生 iPad .app，出现在“应用程序”并加入桌面

用户进一步明确：希望 Unlimited 出现在应用程序中，并被添加到桌面。因此不再只依赖 Safari 型 WebClip：

### 8.1 安装到 iPad 的真实原生应用

- 用 macPad 自带 `macpad_applink.sh` 安装了一个真正的 iOS App 包（不是网页书签）：
  `/var/jb/Applications/MacPadLink-Codex-Unlimit.app`。
  身份：`CFBundleIdentifier=com.macwsguide.link.Codex-Unlimit`，`CFBundleDisplayName=Codex Unlimit`，
  `CFBundleExecutable=MacPadLink`，`MacPadBundlePath=/Applications/Codex Unlimit.app`。
- 安装命令和结果：
  `sudo /var/jb/bin/bash /var/jb/usr/macOS/bin/macpad_applink.sh add '/Applications/Codex Unlimit.app' 'Codex Unlimit' /var/jb/var/mobile/codex-unlimit-app-icon.png`
  → `installed /var/jb/Applications/MacPadLink-Codex-Unlimit.app`。
  `uicache -l` 实际返回
  `com.macwsguide.link.Codex-Unlimit : …/procursus/Applications/MacPadLink-Codex-Unlimit.app`，是原生应用注册表记录；
  不是上一节的 WebClip 目录。主屏幕名称为 `Codex Unlimit`，图标三档 AppIcon*及LaunchIcon均为本报告的自绘PNG。
- 从真实注册入口 `uiopen --bundleid com.macwsguide.link.Codex-Unlimit`（rc0）启动成功：
  MacPadLink 进程出现，hostd 日志 `launch-path accepted requested=/Applications/Codex Unlimit.app …`
  → `application-reopen … result=window-ready` → `state busy=NO phase=就绪`，最终窗口进程 PID24168。

### 8.2 mac 端的独立应用窗口与真实界面验收

- 新建持久 `/Applications/Codex Unlimit.app`（macOS应用包）：
  - `Contents/MacOS/CodexUnlimit`，arm64 Mach-O，源 `codex_unlimit_app_legacy.m`；
  - `Contents/Resources/AppIcon.icns`（自绘图标转换）；`Contents/Info.plist`：
    `CFBundleIdentifier=com.macpad.codex-unlimit.desktop`、显示名 `Codex Unlimit`、普通前台 Cocoa App；
  - 源文件及中间工程 `codex_unlimit_app.m`、`CodexUnlimit-Info.plist`、`CodexUnlimit.icns` 在本目录。
- 初版使用新式 `WKWebView`，窗口能建立但网页所在视图持续空白（WebKit out-of-process WebContent没有在此chroot呈现）；
  该尝试已废弃，不把空窗口当成功。最终换为 Ventura仍可用的 AppKit `NSWindow + WebKit WebView`（legacy、
  in-process），重新编译并只替换可执行文件。最终窗口实际显示完整网关UI：
  左侧 Codex Unlimit、新对话/dot/项目，中央“有什么可以帮忙？”及
  `my-wjh-ipadpro`、`选择工作区`、权限 `完整访问权`、模型 `GPT-6.3 Astra Ultra` 均可见。
  真机mac framebuffer证据 **`round238_legacy_ui.png`**，此时原生应用 PID24168 CPU约0.1%、RSS约206MB。
- 注意原 `codex_unlimit_app.m` 是新式WKWebView失败版本，只留作改进记录；冷启动恢复和最终部署对应
  `codex_unlimit_app_legacy.m`。窗口加载地址始终是本机 `http://127.0.0.1:8787/`，网关仍由launchd自启。

### 8.3 签名、桌面快捷方式与重启持久化

- 新编译二进制先被 AMFI SIGKILL；确认仅 linker-signed并不够。最终用设备
  `/var/jb/usr/bin/ldid -S<经 merge_third_party_entitlements.py 合并、去 platform-application 的 entitlement>`
  签名成功，最终 CodexUnlimit CDHash `5e22b302a24edebd5ed9a8197896329b8541db94`。
  MacPadLink 模板/新副本 CDHash `570872b951e8fba917b472a3c90ac368c2067d74`。两者加入 trustcache后，
  hostd真实启动并 window-ready（`round229`初版到`round238`最终版）。不记录任何凭据。
- `macos_gui.sh` 再更新，最终 SHA-256
  `216de9cbe05c5243434025f17b87a579efb27e5bc50282ca16ead76de2e14bc7`
  （备份 `.../backup/macos_gui.sh.before-r240`；前版d88f…备份before-r206已保留）。`restore_dsh_runtime_trust()`
  在上述两个持久文件存在时分别恢复两枚CDHash；已 `bash -n` rc0并真实运行 `macos_gui.sh trust` rc0
  （19:30:28→19:31:46，未重启GUI）；验收时原生app24168仍在运行，网关97966/DSH50220/TCC63533/securityd98476存活。
  与上一轮一样未再次重启整机，下一次自然启动靠此持久trust恢复来接纳新app。
- **桌面快捷方式**：在macOS用户 root 的桌面创建符号链接
  `/Users/root/Desktop/Codex Unlimit.app -> /Applications/Codex Unlimit.app`
  （宿主 `/var/mnt/rootfs/private/var/root/Desktop/Codex Unlimit.app`，root:mobile，目标为chroot内绝对路径）。
  在macPad桌面上它指向刚验收过的应用；iPad主屏幕/应用程序则由原生uicache注册（`com.macwsguide.link.Codex-Unlimit`）提供。
- 最终保留的入口：
  1. **Codex Unlimit 原生应用**（uicache 注册的 `.app`，首选；出现在应用程序/主屏幕，启动真实窗口）；
  2. mac桌面 `Codex Unlimit.app` 别名；
  3. 原Safari地址与网关自启仍可备用；早先WebClip已移除，避免重复图标。

## 9. 19:34–19:45 追加：ChatGPT 原生主屏幕应用

- 按同样的 macPadLink 机制安装原生 iOS 应用：
  `/var/jb/Applications/MacPadLink-ChatGPT.app`，`CFBundleIdentifier=com.macwsguide.link.ChatGPT`、
  显示名称 `ChatGPT`、`MacPadBundlePath=/Applications/ChatGPT.app`、`CFBundlePackageType=APPL`。
  图标由已安装 ChatGPT.app 的官方 `Contents/Resources/electron.icns` 1024px转换到
  `chatgpt-app-icon.png`（490240字节），由 `macpad_applink.sh` 写成各 AppIcon、LaunchIcon。
  本目录保留该转换后的 PNG；未改 mac guest ChatGPT.app 本体的图标/签名。
- `sudo /var/jb/bin/bash /var/jb/usr/macOS/bin/macpad_applink.sh add '/Applications/ChatGPT.app' 'ChatGPT' /var/jb/var/mobile/chatgpt-app-icon.png`
  返回 `installed /var/jb/Applications/MacPadLink-ChatGPT.app`。`uicache -l` 同时列出
  `com.macwsguide.link.ChatGPT` 与 `com.macwsguide.link.Codex-Unlimit`，所以 ChatGPT 与 Unlimited
  一样已进入真实应用注册表/应用程序列表，并在 iPad 主屏幕出现同名 ChatGPT 图标。
- 从新入口 `uiopen --bundleid com.macwsguide.link.ChatGPT` rc0，出现 iPad 原生 MacPadLink进程，
  hostd 日志实际 `launch-path accepted requested=/Applications/ChatGPT.app`，启动 mac guest ChatGPT。
  当时旧 ChatGPT PID5491被 hostd 判作 windowless 后由新冷启 PID36735取代；说明入口确实通向真实
  ChatGPT而不是网页书签或空 stub。
- **本次验收的遗留状态必须如实说明**：多次冷启/自动重启（36735、37513、37827、38715、39958）都停在
  白底灰标的启动页。日志并非完全没启动：main frame finished load、React root render requested、
  local stdio app-server initialize成功都有出现，但没有到 `app routes mounted` 或
  `Local Work executor connected to rendezvous`；之后出现 `MaxListenersExceeded...11 render-process-gone listeners`
  并持续卡住。期间 `kern.memorystatus_level` 在ChatGPT启动后从约77掉到11，mac guest swap仅384MB总/约169MB用，
  总RSS看似被压缩，和早先正常实例稳定50不同。这是本次追加验证中出现的环境/内存问题，不能宣称新入口已把
  完整已登录界面重新显示出来，也不能把卡启动页归因于图标或MacPadLink。
- 为尝试恢复曾重启设备内 DSH job（`launchctl kickstart -k`，随后又 unload/load一次）；
  当前新 DSH wrapper PID39526、node PID39547，复查无认证 HTTP401且 `launchctl list` 为0，服务已恢复；
  gateway仍97966、自动启动作业仍加载。多次 TERM 后 hostd 会在约2.5秒后自动再拉起 ChatGPT，
  所以最后没有把“已关闭”当作修复。当前应让设备正常重启以清除被压缩/泄漏的内存状态，再直接点新
  **ChatGPT** 主屏幕图标验证已登录界面；不要在内存可用值11时继续并行冷启动多个大应用。
- 结论分两层：**图标安装、原生注册与点击到 hostd 启动路径已证实；本次无法保证点击后立即加载完成，
  当前 ChatGPT 冷启仍卡启动页，需要重启恢复，不应把这一段写成已完全通过。**

## 10. 20:26–20:28 最终调整：去掉中间壳，ChatGPT / Unlimited 改为单层直达入口

用户追问启动时为何先出现一个后台 app、再出现屏幕中的 app，并要求改为一层。原因和修复如下：

- 第8/9节使用 `macpad_applink.sh` 安装的 `MacPadLink-Codex-Unlimit.app`、`MacPadLink-ChatGPT.app`
  是真正注册在 `uicache` 里的 iOS 应用，它们以 UIApplication 前台启动，随后只是把
  `macwshost://open-app?path=…` 交给 hostd。iPad 多任务因此会先看到一个原生 MacPadLink 壳，
  然后 hostd 才把 macPad 中真正的 macOS app 窗口带出。进程实测两层分别存在：
  MacPadLink-Codex-Unlimit PID48076 与 CodexUnlimit PID48094；
  MacPadLink-ChatGPT PID49863 与 mac ChatGPT PID49955。壳进程会留在后台，故在切换器/后台里可见。
  这不是 ChatGPT 重复实例，也不是 Unlimited 的页面自己跳转；是 macPadLink 两层设计的固有现象。
- **最终一层方案**：移除两个 MacPadLink 壳及注册，改用 macPad 自带、官方 README 同样描述的
  `UIWebClip → macwshost://open-app?path=...` 直达方式：
  - `sudo macpad_applink.sh remove '/Applications/ChatGPT.app'` → `removed /var/jb/Applications/MacPadLink-ChatGPT.app`；
  - `sudo macpad_applink.sh remove '/Applications/Codex Unlimit.app'` → `removed /var/jb/Applications/MacPadLink-Codex-Unlimit.app`；
  - `/var/jb/usr/macOS/bin/macws-webclip add-app '/Applications/ChatGPT.app'` → `ok 已把「ChatGPT」添加到 iPad 主屏幕`；
  - `/var/jb/usr/macOS/bin/macws-webclip add-app '/Applications/Codex Unlimit.app'` → `ok 已把「Codex Unlimit」添加到 iPad 主屏幕`。
  `uicache -l` 已不再有 `com.macwsguide.link.*`；两个 wrapper 目录均确认不存在，旧 wrapper 进程已 TERM；
  真正运行的 mac apps PID49955/48094 未受影响，继续运行。
- 最终两个主屏幕入口是真正单层 WebClip（只做 URL 直达，不再有第二份 iOS 壳应用）：
  - `macpad-app-com.openai.codex.webclip`：标题 `ChatGPT`，URL
    `macwshost://open-app?path=/Applications/ChatGPT.app`，自动生成的 icon.png 25265字节。
  - `macpad-app-com.macpad.codex-unlimit.desktop.webclip`：标题 `Codex Unlimit`，URL
    `macwshost://open-app?path=/Applications/Codex%20Unlimit.app`，icon.png 23788字节。
  两者 `FullScreen=False` 是该官方工具默认值；DSH 的旧WebClip保持不变。
- **实测直达**：以 `uiopen --url '<上面的URL>'` 分别触发，两者均 rc0；hostd 日志显示
  `launch-path accepted requested=/Applications/ChatGPT.app` → `launch-app reuse … pid=49955`；
  以及 `launch-path accepted requested=/Applications/Codex Unlimit.app` → `launch-app reuse … pid=48094`。
  `ps` 只剩两个实际 mac 应用进程与网关/DSH，没有任何 `MacPadLink-ChatGPT` 或 `MacPadLink-Codex` 进程。
  最终mac framebuffer `round280_one_layer.png` 是稳定完整 Codex Unlimit 原生窗口，内存约68%。
- **取舍**：去掉中间壳后，这两项不再以真正 iOS `.app` 的身份出现在 `uicache`/系统“应用程序”容量列表中；
  它们是标准主屏幕 WebClip 快捷方式，macOS 应用本身仍在 macPad 的 Applications 中。要有 macPadLink 原生 `.app`
  图标就必然经过该启动壳（两层）；要一层则用此 WebClip。当前按用户“改成一层的”采用后者。
