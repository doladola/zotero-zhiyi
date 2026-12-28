# 参与知译开发

先建立 Issue，写清背景、范围、非目标、验收条件、测试和兼容性影响。安全问题请遵循 [安全说明](SECURITY.md)。产品范围、权限、同步及更新机制变动需先讨论。

1. 从最新远程 main 建立短期分支，例如 `fix/12-credential-loading`。每个分支解决一个问题或一组密切相关的问题。
2. 缺陷先写失败的回归用例，然后做最小修复。按[开发指南](docs/development.md)验证。
3. 使用 Conventional Commits，例如 `fix(credentials): 保护读取中的端点密钥`。使用公开化名和 GitHub noreply 邮箱，检查作者与提交者。暂存后运行 `python scripts/check_privacy.py --staged`。
4. 提交 PR，列出关联 Issue、验证证据和未验证项。仅对完全解决的问题使用 Closes。
5. 维护者核对 CI、隐私、安全与实机证据，解决所有意见后 Squash Merge。合并后复核 main 检查，再安排发行。

使用两空格缩进的 JavaScript 和四空格缩进的 Python，UTF-8、LF。用命名明确表达行为，重要边界用 JSDoc 说明。运行 `npm run format`，禁止将开发依赖打入插件。

## 本地隐私检查

审阅 .githooks 两个脚本并确认不会覆盖现有 hooks 后，可执行 `git config --local core.hooksPath .githooks`。提交时检查暂存区和身份，推送前检查对应历史。默认使用 python，可在本机用 ZHIYI_PYTHON 指定解释器。也可在本地设置 ZHIYI_PRIVATE_TERMS，每行一个需额外拦截的设备名或私人标识。切勿提交这些值。校验器只报告问题类别。

使用项目化名或与 GitHub noreply 地址匹配的账号名。扫描覆盖目标提交可达的文件和历史，不能替代对其他分支、标签、截图及个人身份的人工复核。
