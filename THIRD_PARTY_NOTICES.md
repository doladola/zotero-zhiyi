# 知译的授权和第三方说明

项目维护者已确认有权将知译项目代码及当前图标 `src/icon.svg` 按 [MIT 许可](LICENSE)分发。版权署名使用 ZhiYi contributors。后续如更换图标或引入第三方素材，请在合并前重新核实来源、许可及署名要求。

知译是独立开发的第三方 Zotero 插件，与 Zotero 官方及 Corporation for Digital Scholarship 无隶属关系，未获官方背书。Zotero 是 Corporation for Digital Scholarship 的注册商标。请参阅 [Zotero 商标说明](https://www.zotero.org/support/terms/trademark)。

## 安装包

插件使用宿主提供的 API，无第三方运行时依赖。构建时从本仓库白名单拼接入口，附上完整 LICENSE。安装 ZIP 仅封装同一 XPI，不分发 Zotero 源码、运行程序、模拟服务、测试证书或开发工具。

## 开发依赖

Node.js、Python、OpenSSL、GitHub CLI 和工作流工具按各自许可使用。npm 包的具体版本、来源、完整性和声明许可见 [package-lock.json](package-lock.json)。在仓库根目录运行 `python scripts/dependency_licenses.py` 可生成当前开发依赖清单。请勿提交带本机环境信息的输出。

现有 npm 开发依赖声明的许可包括 MIT、Apache-2.0、BSD-2-Clause、BSD-3-Clause、ISC 和 BlueOak-1.0.0。CI 检查锁文件中的开发依赖标记、完整性和许可范围。新增许可类型、引入运行时依赖或分发第三方代码前须单独审查原文和分发义务。
