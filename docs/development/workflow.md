# 研发流程

Issue → 里程碑 → 分支 → 失败用例 → 修复 → 本地检查 → PR → 人工审查 → Squash Merge → main 回归 → 版本验收 → 标签 → 草稿 → 授权发行。

使用 bug、enhancement、documentation 等标签区分类型，priority 标签表达风险。状态按 Backlog、Ready、In Progress、In Review、Testing、Done 推进。Projects 不可用时以 Issue、PR、Milestone 跟踪。

PR 要求两个平台的 verify、scan 和 rehearsal 全部通过。无分支保护时由维护者手动核对最新提交和合并身份。允许 GitHub 账号名、显示名、全局 Git 邮箱和 noreply 邮箱。CI 检查合并树及两侧提交历史。主分支检查实际合并提交身份。禁止强推或覆盖发行标签。

CI 仅具读权限。工作流固定完整提交 SHA。更新 Actions 和 npm 依赖时审查来源、锁文件和测试结果。不得把不可信 PR 放在可写工作流中执行。
