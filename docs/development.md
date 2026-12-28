# 开发与验证

使用 Node.js 24、npm 和 Python 3.11 以上版本。CI 使用 Python 3.13。[隔离 HTTPS 测试](development/upgrade-testing.md)还需 OpenSSL CLI。只安装开发依赖。没有全局 Python 时可用 `uv run --no-project python` 替代 `python`。

```sh
npm ci --ignore-scripts
npm run lint
npm run coverage
npm run coverage:core
npm run coverage:services
python -m unittest discover -s tests/packaging
python -m unittest discover -s tests/upgrades -t tests
python scripts/build.py
python scripts/verify.py
python scripts/candidate.py
python scripts/generate_updates.py --rehearse
python scripts/check_privacy.py --history --dist
```

单元测试使用模拟对象与本机 HTTP 服务。构建读取 scripts/modules.json 和 scripts/build.py 中的资源白名单。检查 dist 下合并后的 JS（用 node --check 指定对应文件）、XPI 及安装 ZIP。不要从 src 直接安装拆分后的启动脚本。切换版本时先将旧产物另存到 dist 以外的目录。候选包检查会重新构建并比较字节，在 dist 生成 SHA256SUMS.txt。实机测试请使用独立配置。

界面、事件、凭据与升级修改须按[实机矩阵](development/testing.md)验收。另见[流程](development/workflow.md)和[发行手册](development/release.md)。
