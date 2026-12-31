# macOS 15 (Sequoia) 迁移分支

本分支目标是 macOS 15，而非更换版本显示文字后沿用 macOS 13 的兼容性结论。基线是 main 的 Ventura 13.4 / 22F66 历史验证。当前 **尚未适配或验收 PadMac 的 macOS 15 原生运行路径**，也不提供新的 iPad 安装流程。请勿把本分支当成已可部署的 15 版本。

## 已实施的独立版本核验

在受支持的 Mac、CI 或其他普通电脑上运行（不需要管理员权限）：

- `python3 misc/macos15_metadata.py --live`：在 Mac 上只读调用系统 `sw_vers`。
- `python3 misc/macos15_metadata.py --plist <版本元数据文件>`：只读检查明确提供的 XML 或二进制 plist。
- `python3 -m unittest discover -s misc -p test_macos15_metadata.py -v`：独立回归。

退出 0 表示 macOS 产品、15.x 版本标签及构建标签格式匹配，**不是**签名、系统映像真实性、启动、硬件或者应用兼容判定。退出 1 表示不匹配或读取失败。脚本从不改写版本；`runtime_compatible: null` 表示没有运行时证据。

## 兼容性验收矩阵

所有运行项目必须独立提供受支持环境的实际验证记录。旧版截图、改版本号、单次启动均不能作为完成证明。

| 项目 | 验收条件 | 当前 15 状态 |
|---|---|---|
| 版本目标 | 精确记录 15.x、构建号和测试环境 | 核验工具已实现；CI 待结果 |
| 应用 SDK | 使用支持 macOS 15 的公开 SDK；编译警告与废弃 API 逐项复查 | 未验收 |
| 桌面与窗口 | 开关窗口、拖动、缩放、应用切换及多窗口独立性 | 未验收 |
| 输入 | 手势、键盘、指针、中文输入法及焦点 | 未验收 |
| 显示与性能 | 公共显示与渲染接口；刷新、睡眠恢复、帧稳定性 | 未验收 |
| 文件体验 | 在授权位置读写、导入导出、权限撤销及内容回读 | 未验收 |
| 音频与其他服务 | 公共音频接口、设备断开与恢复、权限检查 | 未验收 |
| 应用 | Finder/Preview 等按应用、操作与版本单独验证 | 未验收 |
| 保存及恢复 | 实际文件数据、重启恢复、错误提示与安全备份 | 未验收 |
| 原生 iPad 启动 | 依赖项目现有非标准特权机制；不属于本次支持范围 | 未实现 / 未验收 |

Apple 官方参考：[macOS Sequoia 15 Release Notes](https://developer.apple.com/documentation/macos-release-notes/macos-15-release-notes)、[支持的 Mac](https://support.apple.com/en-us/120282)。受支持的 Mac 上可通过 Apple 正常更新方式获得系统。不要修改或关闭系统安全保护来通过测试。此分支不包含 Apple 系统二进制，也不升级任何绕过系统安全检查的模块；既有 Ventura 代码与原分支保留。
