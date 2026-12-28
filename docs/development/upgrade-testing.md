# 隔离 HTTPS 更新测试

从仓库根目录运行以下命令。需要 Python 3.11 以上版本和支持 EC、`req -addext` 的 OpenSSL CLI，建议使用 OpenSSL 3。Windows 优先查找 PATH 中的 OpenSSL，其次尝试 Git for Windows 附带的工具。缺少依赖会导致测试失败。

```sh
python -m unittest discover -s tests/upgrades -t tests
```

成功时 unittest 报告 OK。定位失败可加 `-v` 查看用例名。仅记录用例、工具版本、预期及实际结果，避免上传原始日志、路径和证书。CI 在 Windows 和 Ubuntu 的 verify 中执行同一命令，不需要 Secrets。

## 数据流

1. `certificates.py` 在临时目录创建有效期一天的 CA 和服务器证书，客户端仅信任本次 CA。系统证书库和 Zotero 配置保持原样。
2. `server.py` 启动两个仅监听 IPv4 回环地址的 HTTPS 服务，分别使用操作系统分配的端口。服务只返回指定路由的内存内容，不提供文件系统访问。
3. `fixtures.py` 从构建白名单读取文件，在内存中创建 1.0.2 和 1.0.3 两个合成 XPI，更新地址指向本次清单服务。源码与 dist 均不写入。这些版本不代表发行计划。
4. `client.py` 请求 latest 入口，跟随最多三次重定向。每一跳只能访问这两个 HTTPS 来源。仅接受明确提供单个 Content-Length 的完整响应，清单上限 64 KiB，附件上限 4 MiB，默认连接及单次读取超时为 3 秒。
5. 测试先检查单一候选、版本递增、兼容范围和附件地址，再核对下载摘要、预期安装包字节及包内声明。异常时不保存附件。退出上下文时停止服务、等待线程并清理临时目录。

## 复用与限制

后续实机测试可在同一 Python 进程的 `with environment() as lab` 作用域内复用 `lab.old`、`lab.new`、`lab.url` 和 `lab.folder / "ca.pem"`。仅可在独立测试配置中信任临时 CA 的公有证书。禁止导入私钥、修改系统信任或关闭证书检查。强制终止进程可能跳过清理，需核对本次临时资源，切勿归档或上传。

本套件的测试客户端使用受控响应和固定版本，不模拟 Zotero 的全部更新决策。真实匿名下载、GitHub 重定向、Zotero 原生更新、重启与数据保留仍需单独验收。正式构建继续执行[稳定通道规则](upgrades.md)，拒绝回环更新地址。
