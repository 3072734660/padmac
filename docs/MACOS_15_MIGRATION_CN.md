# macOS 15 (Sequoia) 迁移分支

目标为 macOS 15；原始 Ventura 13.4 / 22F66 是历史基线，不代表 15 已适配。本分支**没有完成或验收 iPad 上的 PadMac 原生 macOS 15 运行**，不能用于新的部署。既有非标准特权和系统保护绕过机制不属于本次改造范围。

## 独立核验入口

在受支持的 Mac、CI 或普通电脑上（无需管理员权限）：

- `python3 misc/macos15_metadata.py --live`：在 Mac 上只读调用系统 `sw_vers`。
- `python3 misc/macos15_metadata.py --plist <版本元数据文件>`：检查明确提供的 XML / 二进制 plist，拒绝重复键。
- `python3 -m unittest discover -s misc -p test_macos15_metadata.py -v`：独立回归。
- 普通 Mac 的 OCR：`swift misc/vision_ocr.swift --list-languages` 查询真实支持语言；`swift misc/vision_ocr.swift --json --languages zh-Hans,en-US <图片>` 请求简体中文与英文，繁体使用 `zh-Hant,en-US`。

退出 0 只表示 macOS 产品、15.x 与构建标签格式匹配，不代表系统真实性、启动或运行时兼容；退出 1 表示不匹配或读取失败。工具不改写版本，`runtime_compatible: null` 始终表示尚无运行时证据。

## 尚未验收的项目（单一清单）

完成独立测试后无需再添加重复日志；实际验收成功后从本清单移除对应项。不要用旧系统截图、模拟回执或更换版本号作为证据。

- [ ] 真实受支持 macOS 15 主机：实际 `sw_vers` 与独立回归；ARM64 独立通道尚无真实回执；Intel 结果不替代 ARM64 或 iPad 原生运行验收。
- [ ] 公开 SDK：其余组件编译与废弃 API 检查；Vision OCR 同图简繁中文与拉丁字母混合识别、实际用户图片和文档识别质量仍待验收。
- [ ] 用户体验：桌面/窗口、应用启动与切换、手势/键盘/指针/中文输入、显示/音频/睡眠与恢复。
- [ ] 数据与稳定性：授权文件读写、导入导出、权限撤销、重启恢复及错误反馈。
- [ ] 实际 iPad 原生运行：未适配，未验收；现有非标准特权路径不属于本次支持范围。

Apple 官方参考：[macOS Sequoia 15 Release Notes](https://developer.apple.com/documentation/macos-release-notes/macos-15-release-notes)、[支持的 Mac](https://support.apple.com/en-us/120282)。通过 Apple 正常更新获取受支持的系统；不要关闭系统保护来通过测试。既有 Ventura 代码保留，本分支不包含 Apple 系统二进制。
