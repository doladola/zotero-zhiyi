# 维护知译

先读 README、docs 和 CHANGELOG。当前基线 v1.0.2，下一阶段准备公开发布，未经授权不要推送或发布。涉及产品范围、权限、同步与升级机制的变化先讨论方案。

- 保持无第三方运行时依赖，保留插件 ID、配置键和译文字段。只处理个人库，勿覆盖原文、其他 Extra 内容或用户手工译文。
- 只在隔离配置和合成数据中测试。不要提交用户资料、真实密钥、日志、第三方 Zotero 源码或构建产物。
- 按 docs/development.md 运行测试和打包。改动界面、事件或凭据后进行 Zotero 实测。报告已验证范围及未验证项。
- 更新版本时检查 manifest、CHANGELOG 和构建文件清单。正式发布前把占位更新 URL 改为已验证的稳定地址。
- 从 Issue 和短期分支开始。PR 走人工审查和矩阵测试。提交前检查作者、提交者、暂存内容和历史。禁止上传本机路径、设备标识、个人邮箱及未脱敏截图。
- 缺陷先写回归用例。模块清单见 scripts/modules.json，必须构建后再安装。开发依赖不得打入 XPI。
- 参阅 CONTRIBUTING.md、docs/development/workflow.md 和 docs/development/release.md。公开、发版及推送标签均须获得明确授权。
