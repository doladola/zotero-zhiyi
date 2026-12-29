# 更新清单校验

知译采用单一稳定通道。清单格式参考 [Zotero 更新示例](https://www.zotero.org/support/dev/zotero_7_for_developers#updaterdf_updatesjson)。以下限制是本项目的发行策略。

## 版本与来源

- Manifest 版本号使用三段 ASCII 十进制数字，每段只有零本身可用零开头。标签必须是对应的 `vX.Y.Z`，拒绝预发布后缀和构建元数据。
- 按三段整数依次比较，例如 `v1.10.0` 高于 `v1.9.9`。正式生成的候选版本必须高于私有基线 1.1.0 和全部历史稳定版本。其他格式的历史标签不参与排序。
- 正式生成时，按[发行手册](release.md)通过 `--previous` 提供每行一个的历史标签，包含已有 Release 的标签。只排除本次新建的 Git 标签，保留同名历史 Release 以检测重发。脚本不联网，无法判断输入是否完整。
- 开发构建允许占位地址 `https://zhiyi.invalid/updates.json`。发行构建只接受 `https://github.com/doladola/zotero-zhiyi/releases/latest/download/updates.json`。首次发行前保留占位地址，直至获批的公开版本 PR。公开后按发行手册立即验证真实匿名链路。

## 最终附件

构建和校验均按 UTF-8 读取 JSON，拒绝重复键及 NaN、Infinity 等非标准数值。XPI 必须包含唯一的 `manifest.json`。校验器直接读取生成的 `updates.json` 和发行 XPI，逐项检查以下内容。

1. `addons` 下只有 `zhiyi@local.zotero`，其 `updates` 数组只有一项。清单各层拒绝缺失或额外字段。
2. `version` 与包内版本、文件名和标签一致。`applications.zotero` 的最低、最高版本分别为 `11.0` 和 `11.0.*`，与包内声明一致。
3. `update_link` 精确指向 `https://github.com/doladola/zotero-zhiyi/releases/download/vX.Y.Z/ZhiYi-X.Y.Z.xpi`。下载地址固定版本，不能使用 latest。
4. `update_hash` 使用 `sha256:` 加发行 XPI 的小写十六进制摘要。即使重新计算外层校验和，也不能绕过这些字段检查。

四个附件在临时目录通过校验后才移入 `dist/release`。已有发行目录会阻止生成。失败后先核对输入和构建目录，再用全新构建重试。

## 离线验证

运行 `python -m unittest discover -s tests/packaging` 和 `python scripts/generate_updates.py --rehearse`。演练先校验源码配置，只在临时副本替换更新地址，使用空历史模拟首次发行，结束后清理。它无法验证匿名 HTTPS 访问、重定向或 Zotero 实际升级。后续需使用隔离配置和合成数据单独验收。

本机 HTTPS 验证步骤见[隔离更新测试](upgrade-testing.md)。
