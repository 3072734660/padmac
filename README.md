# padmac

> **`15` 迁移分支（未部署）**：macOS 15 目标核验与验收范围见 [迁移说明](docs/MACOS_15_MIGRATION_CN.md)。下方 macOS 13.4 内容均为原有历史基线，不代表 15 已适配。请勿按旧部署流程使用本分支启动 15。

**把你的越狱 iPad 变成一个可以直接用手指操作、也能接键盘的 macOS 工作区。**

padmac 来源于 [macPad](https://github.com/DCMMC/macPad) 项目。本仓库是 macPad 的中文 fork——用中文重写说明文档，并整理适合实际部署和恢复的流程；上游代码、贡献者和 GPL-3.0 许可都保留。

![padmac 效果：iPad 上的 macOS 13 中文桌面](docs/images/padmac-desktop-cn.png)

> [!WARNING]
> padmac 是**实验性的越狱研究项目**。它需要已越狱的 iPad、完整且合法获得的 macOS 文件系统、与具体系统版本匹配的私有接口，以及可回滚的备份。不是普通 App Store 应用，也不要把“能启动”当成“任何应用都兼容”。

## 它会带来什么效果？

### 一整个 macOS 桌面，不是远程桌面，也不是虚拟机

你在 iPad 上看到的是 macOS 自己的 WindowServer、Finder、Dock、菜单栏和 Mission Control：

- **完整桌面模式**：Finder 窗口、Dock、顶部菜单栏、桌面图标和 macOS 的日常窗口工作流都在；
- **原生窗口模式**：每个 macOS 窗口对应一个 iPadOS `UIWindowScene`，可以参与台前调度（Stage Manager）；
- **iOS 与 macOS 同时显示**：coexist 模式下，macOS 可以显示在 iPadOS 窗口里，iPad 仍能继续用；也支持 exclusive 模式把物理屏幕交给 macOS；
- **原生 GPU 图像路径**：通过 IOSurface + Metal 呈现，**正常路径不依赖 VNC/RFB**；VNC 只作为诊断和救援入口。

### 触控就是鼠标，键盘就是 macOS 键盘

- 直接在 macOS 画面上**点、拖、滚动、框选、移动/缩放窗口、右键**；
- 双指缩放/旋转、Mission Control 手势、桌面级的指针输入；
- Magic Keyboard 和底部软件快捷键栏会按当前焦点窗口路由给 macOS，包括方向键、Control/Command 组合键；
- **iOS 中文输入法**的候选词/组合文字会提交给当前 AppKit 窗口，中文也能在 macOS 应用里正常输入。

### 能跑真正的 macOS 应用

在兼容范围内可以运行 macOS arm64 应用和系统应用，例如：

- Finder、Terminal、活动监视器、系统设置、预览、文本编辑、计算器；
- Maps、天气等系统应用；
- VS Code/Electron、Steam 客户端、Office 应用等工作负载（属于范围有限的适配）。

触控应用切换、文件导入/导出、跨应用拖放、打开/保存面板、剪贴板、音频输出、定位、锁屏/睡眠协调、温度遥测等 iPadOS ↔ macOS 互通也在项目范围内。

### 把 macOS 应用「放」到 iPad 主屏幕上

macOS 里装好的应用可以**映射成 iPad 主屏幕图标**，不用先开桌面再去找它：

- 在 macOS 的应用程序文件夹（或 `/Applications`）里打开 **「添加到 iPad 主屏幕」**，搜索、⌘ 多选或把 app 拖到它的图标上，再点添加；
- iPad 主屏幕会出现对应快捷方式，名称与 Finder 里的中文名一致（例如「计算器」「Visual Studio Code」）；
- 点这个图标时，**macOS 没运行会先启动 macOS，再直接打开那个应用**；
- MacWSHost/padmac 的控制中心里也有「把 macOS 应用添加到主屏幕」按钮；
- 删除主屏幕图标只是删掉快捷方式，**不会删除 macOS 里的应用**；在 macOS 里删掉应用后，后台任务也会自动移除对应图标。

它底层是一个 `UIWebClip` 快捷方式（`macwshost://open-app?path=/Applications/xxx.app`），添加时不需要重启 SpringBoard。

### iPad「文件」与 macOS 文件夹互相映射

在 iPad **「文件」App → 我的 iPad → macPad**（目录名沿用原实现）里，可以直接看到 macOS 的文件夹和 iPad 相册：

| iPad「文件」App | 对应 macOS | 行为 |
| --- | --- | --- |
| 桌面 / 文稿 / 下载 | macOS 的 `~/Desktop`、`~/Documents`、`~/Downloads` | **实时同步、iPad 端只读**：可以打开、拷出、分享；在 iPad 上修改不会写回 macOS |
| **放入 macOS** | 收件箱，随后移到 macOS `~/Downloads` | **可写入口**：放进来的文件约 3 秒后自动出现在 macOS 的「下载」，之后在 macOS 里就能编辑 |
| macOS 里的 `~/Pictures/iPad 照片` | iPad 相册（只读） | macOS 的图片、视频软件可以直接打开，不需要先把照片拷出来 |

数据在 macOS 原位置，不是复制一份；iPad 端只读是因为 iPadOS 16 的 bindfs 挂载由内核强制只读，所以项目用「**macOS 是数据源，iPad 只读查看 + 可写收件箱**」的设计。重新越狱/启动 macOS 时挂载会自动恢复。通讯录、日历等没有做映射，macOS「照片」App 也没有接入。

### 锁屏后继续执行 ChatGPT 本地任务

从 2026-12-30 的 hostd 版本开始，macPad 工作区进入睡眠（包括锁屏导致的睡眠）时，`macwshostd` 会把通过 padmac 启动的 **ChatGPT 本地执行器进程树**排除在 `SIGSTOP` 挂起之外。因此配置在 ChatGPT 会话里的本地工作区定时任务，可以在屏幕关闭时继续访问 iPad 内的 macOS 工作区，例如 `/private/var/root/Desktop/stellaros`。

- 只匹配会话根可执行文件 `/Applications/ChatGPT.app/Contents/MacOS/ChatGPT`；其 Codex/CLI 子进程随该树保留，其他 Aqua 应用和普通 `custom-path` 应用仍按原逻辑休眠。
- 显示合成、VNC、触摸/窗口交互仍然休眠；这不是“熄屏后还能继续点界面”的功能。
- 后台执行会增加待机功耗和发热，长时间运行建议保持接通电源。
- 该版本已经构建并部署，hostd 会打印 `workspace-power keepalive ...`；整夜定时任务是否落在本地执行器，最终仍应以那次 ChatGPT 自动化运行报告为准。

### 预览（Preview）打开图片

Preview 现在可以通过 hostd 正常打开图片并显示窗口，不再因 macOS 相机服务不可用而在约一分钟后 `signal-11` 退出。该问题实际来自 `ImageCaptureCore` 的 XPC 连接在失效时被并发释放，不是图片文件或 `NSPSMatrix` 日志的问题；修复在 `libmachook` 的连接生命周期兼容层中完成。

“从相机/扫描仪导入”“从 iPhone 导入”等依赖 macOS ImageCaptureCore 相机 XPC 服务的功能仍不可用；这些服务（`com.apple.ptpcamerad`、`com.apple.mscamerad-xpc`）目前没有在 chroot 中提供。本次修复只保证普通图片打开稳定。

### 中文界面的 macOS

当前记录中的实拍可以看到：**中文菜单栏、中文 Finder 侧栏、中文系统菜单**，以及完整的 Dock 图标行。效果图来自 iPad 上的真实 macOS 会话，不是合成图；见上图和 [docs/images](docs/images/)。

### 刷新率与性能

在已验证的 ProMotion 硬件上，渲染面采用自适应 80–120 Hz 窗口。上游记录中的参考数据：

- M2 窗口模式，VS Code TestUFO 约 **117.7–117.9 FPS**；
- 4K60 YouTube 前景播放约 **59.2 FPS**，面板调度仍在约 119.9 Hz；
- M2 上 arm64 Unity 2022.3.62f2 的《7 Days to Die》启动/标题路径约 **116 FPS**。

这些是**具体设备、具体工作负载**的历史实测，不是任何 iPad 或任何应用的性能保证。完整证据以 [docs/evidence](docs/evidence/) 的带日期记录为准。

## 适用的设备/系统

macPad 上游当前公开的验证矩阵如下（padmac fork 不扩大这个保证范围）：

| 设备 | 越狱 | macOS 用户态 | 状态 |
| --- | --- | --- | --- |
| iPad13,6（M1），iPadOS 16.3.1 / 20D67 | Dopamine rootless | Ventura 13.4 / 22F66 | 主要、最广泛的验证目标 |
| iPad14,5（M2），iPadOS 16.0 / 20A8372 | Dopamine rootless | Ventura 13.4 / 22F66 | 显示、输入、音频、VS Code、Steam、精确 arm64 Unity 路径已验证，覆盖较窄 |
| iPad14,3（M2），iPadOS 16.5.1 / 20F75 | Dopamine rootless | Ventura 13.4 / 22F66 | 移植候选：编译/AGX/工作区启动已到运行时见证，最终像素/交互仍待验证 |
| iPad13,7，iPadOS 16.6 | NathanLR | Ventura 实验 | 当前 CoreTrust/签名链不支持 |
| 其他设备/系统版本 | 未知 | 未知 | 必须当作全新移植目标 |

**不要把“M 系列设备都能用”当成事实。** 私有框架 UUID、指令模式、GPU ABI 和越狱 trust 行为都与具体系统构建有关。

## 部署方式（速览）

完整前提、备份、构建、启动、重启恢复和排障步骤见独立的 **[docs/部署流程.md](docs/部署流程.md)**。这里只列最短步骤：

1. 准备已越狱的 iPad（Dopamine rootless）、完整的 macOS Ventura 13.4 / 22F66 文件系统，放到 `/var/mnt/rootfs`。**macOS 系统和 Apple 私有框架不随本仓库分发**，请自行合法取得。
2. 在设备上准备好 Theos（`/var/jb/var/mobile/theos`），克隆本仓库并构建安装：

   ```bash
   git clone https://github.com/3072734660/padmac.git /var/jb/var/mobile/padmac
   THEOS=/var/jb/var/mobile/theos \
     bash /var/jb/var/mobile/padmac/misc/build_on_ios.sh
   ```

3. 安装后初始化信任并启动：

   ```bash
   sudo bash /var/jb/usr/macOS/bin/postinst.sh
   sudo bash /var/jb/usr/macOS/bin/macos_gui.sh production
   sudo bash /var/jb/usr/macOS/bin/macos_gui.sh status
   ```

4. 想正常停止时用 **停止 macOS** 按钮，或在 iOS shell（不是 chroot 内）执行：

   ```bash
   sudo bash /var/jb/usr/macOS/bin/macos_gui.sh stop
   ```

### 重启之后

重启 iPad 后当前越狱会退出。打开 **Dopamine** 重新越狱，然后点主屏幕上的 **padmac** 图标，它会自动检查并启动 macOS（不必连电脑）。更详细的“重启后恢复”与“完全不启动”的说明在 [docs/部署流程.md](docs/部署流程.md)。

> 注意：只是把显示端 MacWSHost 划掉、切到后台或按 Home 并不会停止 macOS；真正的停止入口是控制中心的 **停止 macOS** 按钮或上面的 `macos_gui.sh stop`。

## 已知边界

- 这是受控研究 beta，不是面向所有用户的稳定产品；不要让未知系统版本直接套用硬编码适配。
- Safari/macOS WebKit、部分 Electron/Catalyst 应用、部分系统设置扩展和若干特权 Helper 仍受 iPadOS 策略、服务限制或签名链影响；具体以 [docs/evidence](docs/evidence/) 的最新记录为准。
- 各种应用兼容性属于**范围有限的验证**；“能打开”不等于完整交互、保存、网页渲染或长期稳定。
- Preview 的普通图片打开已修复；相机/扫描仪设备导入仍依赖尚未支持的 ImageCaptureCore XPC 服务。
- 锁屏保活只针对 ChatGPT 本地执行器进程树，不保活普通 GUI 应用或 VNC 画面；它会增加待机功耗，也不能绕过 ChatGPT 自身的额度、网络或执行环境限制。
- 不要提交 Apple 私有二进制、macOS rootfs 文件、商业应用或游戏数据到 Git。
- 设备上的信任缓存是易失的，重启后需要重新越狱和重建；不要绕过项目的 trustcache/签名检查来“让它先跑起来”。

## 更多文档

- **[部署流程（中文详细版）](docs/部署流程.md)**
- 工程手册与代理约束：[AGENTS.md](AGENTS.md)
- 应用安装/导入说明：[docs/app-installation.md](docs/app-installation.md)
- 兼容性路线与范围：[docs/macpad-compatibility.md](docs/macpad-compatibility.md)
- 运行开关：[docs/runtime-switches.tsv](docs/runtime-switches.tsv)
- 证据索引：[docs/evidence/](docs/evidence/)
- 上游总项目指南：[DCMMC/MacWSBootingGuide](https://github.com/DCMMC/MacWSBootingGuide#readme)

## 来源、鸣谢与许可

**本项目来源于 macPad 项目：<https://github.com/DCMMC/macPad>。**
本仓库是它的 GitHub fork，保留了 `forked from DCMMC/macPad` 的关系。README 与部署文档是中文重写/整理；上游代码、证据与历史记录中的署名与版权不变。

- 原 macPad 项目及其贡献者
- [khanhduytran0/MacWSBootingGuide](https://github.com/khanhduytran0/MacWSBootingGuide)
- [zhuowei/iOS-run-macOS-executables-tools](https://github.com/zhuowei/iOS-run-macOS-executables-tools)
- [Asahi Linux](https://asahilinux.org/)

本仓库继承上游 **GNU General Public License v3.0** 许可，详见 [LICENSE](LICENSE)。如果使用、修改或分发本项目，请遵守 GPL-3.0 并保留原项目的来源与作者署名。

> “macOS”“iPad”“Apple” 是 Apple Inc. 的商标。本项目与 Apple 无关联，也未获得 Apple 的认可或授权。
