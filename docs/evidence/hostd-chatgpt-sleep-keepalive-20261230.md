# hostd 锁屏保活 ChatGPT 本地执行器（2026-12-30）

## 背景

2026-12-30 06:23 的 ChatGPT 自动化“检查 StellarOS 全流程”没有在本地
macOS 工作区执行。会话绑定的执行目标是 `local_executor`，`cwd` 为
`/private/var/root/Desktop/stellaros`；但触发时 iPad 工作区处于锁屏休眠，
ChatGPT 进程已被 `macwshostd` 挂起，任务实际在隔离环境里从 GitHub 取代码。

## 实现

修改 `macwshostd/main.m`：

- 新增 `IsWorkspaceKeepaliveRootExecutable()`，当前只允许精确路径
  `/Applications/ChatGPT.app/Contents/MacOS/ChatGPT`。
- `CollectWorkspaceApplicationProcesses()` 在遍历 tracked application sessions
  时，如果 session 的根可执行文件命中该白名单，记录
  `workspace-power keepalive id=... pid=... executable=...` 并跳过
  `AddWorkspaceProcessAndDescendants()`。因此整个 ChatGPT 进程树不会被加入
  `SIGSTOP` 列表。
- Finder、Dock、Preview、VS Code 等其他应用保持原有挂起/恢复逻辑。
  显示合成仍受 workspace sleep marker 控制，VNC 和窗口画面不会保持活动。

契约测试位于 `misc/test_host_background_power_contract.py`，断言白名单根在
收集阶段被跳过，同时原有 `SIGSTOP` 路径和精确 executable 校验仍然存在。

## 部署记录

- 构建树：`/var/mnt/rootfs/private/tmp/macpad-full`。
- 候选构建用设备 Theos 完成；部署前用项目 entitlements 重新签名并校验 CDHash。
- 旧 hostd 备份：
  `/var/jb/var/mobile/macpad_rebootfix_20261227/backup/macwshostd.before-chatgpt-keepalive`
  （SHA-256 `4b28977de34730e9e9be5a4d4ae62838b44a65661501850e0bf21d87e3000bd8`）。
- 已部署 hostd CDHash：`a9b43def18c4ad0f159d4b5d87b50ca05b7985c9`。
- 部署后 PID 38451，协议 12，探测结果为
  `rootfs=yes windowserver=yes busy=no phase=就绪`。
- 新 hostd 启动后通过 hostd 拉起 ChatGPT PID 38571，hostd 记录
  `app-session track id=custom-path pid=38571 executable=/Applications/ChatGPT.app/Contents/MacOS/ChatGPT`；
  ChatGPT 界面完整加载，Codex 本地执行器子进程存在。

## 验收边界

已通过本地静态契约测试、设备构建/部署、协议与工作区状态检查，以及
新 hostd 对 ChatGPT 的正常拉起和会话跟踪。

**尚未完成真实锁屏周期后的本地自动化任务验收。** 本次操作中部署后没有发生
用户锁屏事件，因此不能用 `workspace-power keepalive` 的预期日志代替实际
证据。下一次锁屏时需按 `docs/部署流程.md` 第 8.2 节核对 hostd 的 keepalive
日志，并在唤醒后检查该次 ChatGPT 自动化报告是否使用 local_executor 和正确
的 `cwd`。

## 已知限制

- 只保活 ChatGPT 根路径的本地执行器树；不保活普通 GUI 应用，也不保持 VNC。
- 后台运行会增加耗电和发热，长时间使用建议接通电源。
- 如果 ChatGPT 自身退出了进程树、被其他机制终止，或任务没有被 UI/automation
  调度到 local_executor，hostd 白名单不能覆盖这些情况。
