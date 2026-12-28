# 开发与验证

在仓库根目录执行以下命令。使用 Node.js 24 和 Python 3 标准库。已安装 uv 时可用 uv run --no-project python scripts/build.py。

```sh
node --check src/bootstrap.js
node --check src/settings.js
node tests/test.cjs
python scripts/build.py
```

测试使用本机模拟 HTTP 服务与模拟 Zotero 对象。dist 下生成 XPI 和安装 ZIP。新增资源时同步更新脚本白名单。

## 手动集成验收

1. 准备独立 Zotero 11.0 测试配置和独立数据目录，关闭同步。使用模拟服务和虚拟密钥。
2. 安装 XPI，测试设置保存、重启回读和连接。检查请求中的低推理参数。
3. 新增带 arXiv 编号的英文文献，核对自动翻译、中文列、详情和其他字段的展开收起。验证补录摘要、重译、错误响应和卸载后的原始数据。
4. 公开发布前补齐许可证、隐私审查和更新清单，在测试环境验证从旧版升级。1.0.2 用户需手动安装一次带真实更新地址的新版。
