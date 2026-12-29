<p align="center"><img src="src/icon.svg" width="96" height="96" alt="知译"></p>

<h1 align="center">知译 · ZhiYi</h1>

<p align="center"><strong>Zotero自动化翻译助手</strong></p>

<p align="center">
  <a href="https://github.com/doladola/zotero-zhiyi/actions/workflows/ci.yml"><img src="https://github.com/doladola/zotero-zhiyi/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
  <img src="https://img.shields.io/badge/Zotero-11.0.x-CC2936?logo=zotero&amp;logoColor=white" alt="Zotero 11.0.x">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-17675f" alt="MIT 许可"></a>
</p>

<p align="center">
  <a href="https://github.com/doladola/zotero-zhiyi/releases">下载插件</a> ·
  <a href="#快速开始">快速开始</a> ·
  <a href="#常见问题">常见问题</a> ·
  <a href="docs/README.md">使用文档</a> ·
  <a href="#参与贡献">参与贡献</a>
</p>

[![Zotero 文献列表并排显示中文标题与英文原标题，右侧展示所选论文的中文摘要](docs/assets/overview.png)](docs/assets/overview.png)

## 知译能做什么？

- **自动翻译新记录**　开启自动翻译后，新加入的文献会自动翻译标题和摘要。稍后补录的摘要也会自动补译。
- **手动补译旧记录**　选中一篇或多篇文献，右键选择「知译 → 补译标题和摘要」，只补齐缺失的译文。
- **保留原始记录项**　英文标题和摘要完整保留。阅读时可以对照译文，写论文时仍能用 Zotero 插入原文引用、生成参考文献。
- **支持自定义配置**　选择大语言模型（LLM）服务商，自定义翻译提示词，并按模型支持情况调整思考强度。

## 快速开始

### 1. 安装插件

前往 [GitHub Releases](https://github.com/doladola/zotero-zhiyi/releases)，在最新稳定版的 **Assets** 中下载 `.xpi` 文件。

打开 Zotero 11.0.x，进入「工具 → 插件」，点击齿轮图标，选择「从文件安装」，打开刚下载的文件。后续稳定版可通过 Zotero 插件管理器自动更新。

### 2. 配置模型服务

打开「编辑 → 设置 → 知译」，填入模型服务商提供的三项信息，其他设置可保留默认值。

| 设置项 | 填写内容 |
| --- | --- |
| Base URL | 接口地址，例如 `https://api.example.com/v1` |
| API Key | 你的 API 密钥。服务无需密钥时留空 |
| 模型名称 | 要使用的模型 ID |

点击「测试连接」。连接成功后，如希望新文献自动翻译，勾选「自动翻译新增文献」，再点击「保存设置」。

首次安装默认关闭自动翻译。开启后，同步导入的文献也会触发翻译，服务商可能按用量收费。

**查看译文**　在文献列表的表头右键勾选「中文标题」，即可并排查看原标题和译文。选中文献后，可在右侧条目面板阅读译文摘要。

## 常见问题

### 文献与引用

**Q：翻译后会影响我在论文中插入引用吗？**

A：不会。用 Zotero 插入引用或生成参考文献时，仍按所选引用样式使用原始文献信息。

**Q：翻译后原文会被覆盖吗？**

A：不会。译文单独保存在「其他（Extra）」中，原标题和摘要保持不变。卸载插件后，译文也会保留。

**Q：知译会保护我手工校对过的译文吗？**

A：自动翻译和手动补译都会跳过已有译文。只有选择「重新翻译」并确认后，才可能覆盖手工译文。

### 翻译设置

**Q：可以自定义翻译语种吗？**

A：可以。在「翻译提示词」中指定目标语言，例如「将论文标题和摘要翻译成日语」。列表中的列名仍显示为「中文标题」。

**Q：我可以选择 LLM 服务商吗？**

A：可以。知译支持兼容 OpenAI Chat Completions 接口的服务，包括提供该接口的本地模型服务。

**Q：我可以设置思考强度吗？**

A：可以，具体取决于模型。支持的模型可在设置中选择「低推理」或关闭思考。点击「清除推理参数」可恢复服务商的默认设置。

**Q：我可以设置翻译风格吗？**

A：可以。在「翻译提示词」中写下偏好，例如「使用简洁的学术中文，保留公式、模型名称和英文缩写，首次出现专业术语时附上英文原词」。

### 数据与隐私

**Q：我的文献数据如何被保护？**

A：知译只把待译的标题和摘要发给你选择的模型服务，不会自动附带 PDF、笔记、作者或其他 Extra 内容。译文可随 Zotero 元数据同步。翻译未发表的材料前，请确认服务商的数据保留政策。

**Q：我的密钥安全吗？**

A：知译将 API Key 按接口地址保存在本机的登录管理器中。测试连接和翻译时，密钥会发给你配置的服务用于身份验证。请使用可信的服务地址，只在「API Key」栏填写密钥。

**Q：知译会采集我的数据吗？**

A：不会。知译没有遥测或使用统计功能，翻译请求直接发往你配置的服务，不经过知译服务器。详见[隐私说明](docs/privacy.md)。

### 插件更新

**Q：如何从旧版本升级？**

A：使用 v1.2.0 及以上版本时，保持 Zotero 插件管理器的自动更新开启即可。也可以在插件管理器中手动检查更新。

早期私有版 v1.0.2 和 v1.1.0 需先按[安装步骤](#快速开始)安装一次 v1.2.0 或更高版本，之后即可通过插件管理器接收更新。

[故障排查](docs/user/troubleshooting.md) · [版本记录](CHANGELOG.md) · [兼容性与测试记录](docs/development/testing.md)

## 参与贡献

公开发布前，欢迎从以下几件事入手。请先按[贡献指南](CONTRIBUTING.md)建立 Issue，说明场景和预期结果。

- **使用与文档**　按快速开始走一遍，指出哪一步难以理解，附上建议的写法。
- **兼容性验证**　在独立配置中使用合成文献和本机模拟服务，按[测试矩阵](docs/development/testing.md)记录系统、Zotero 版本、预期和实际结果。
- **开发与测试**　从[技术架构](docs/architecture.md)找到相关模块，按[开发指南](docs/development.md)构建并验证。修复缺陷前先写能复现问题的回归用例。

请勿在公开反馈中附上密钥、真实文献、原始日志或个人目录。涉及安全漏洞时请按[安全反馈指南](SECURITY.md)私下报告。

[全部文档](docs/README.md) · [功能与验收](docs/requirements.md) · [设计决策](docs/design/decisions.md) · [第三方与权属说明](THIRD_PARTY_NOTICES.md) · [MIT 许可](LICENSE)
