# 技术架构

scripts/modules.json 列出共享脚本作用域与加载顺序。构建将这些模块合并为 XPI 根目录的 bootstrap.js。设置页独立加载 settings.xhtml 与 settings.js。

| 源码 | 职责 |
|---|---|
| core/validation.js | 地址、参数与模型响应校验 |
| core/items.js | 个人库资格、待译判断、Extra 提取与合并 |
| services/client.js | 非流式 Chat Completions、超时和取消 |
| services/queue.js | Notifier、1.8 秒防抖、串行去重、重试和写回复核 |
| ui/extra.js | 识别 info-box 或 item-box，真实条目与原文匹配时才折叠 |
| bootstrap.js | 生命周期、配置、登录管理器、菜单及详情注册 |

只允许 HTTPS 或回环 HTTP。请求拒绝重定向，仅解析 message.content，过滤推理标签，要求 title、abstract 两个字符串。写入前复核原文、已有译文、配置代次和条目资格。自身写入期间忽略重复通知。队列不跨重启持久化。

保留 zhiyi@local.zotero、extensions.zhiyi.config、chrome://zhiyi、zhiyiTitle、titleTranslation 及 abstractTranslation。设置页按端点异步读密钥，未成功回读时禁用保存和测试，用户明确输入后恢复。DOM 结构变化时应保留原编辑器。

## 排队和并发

手动操作在确认前记录原文、译文、条目及配置代次。延迟事件绑定代次。保存设置会取消排队、退避和在途任务，并清除上一次运行配置记录的新增条目。每次发送和写回前按字段重新核对，跳过变化、冲突和失效内容。事务失败时仅在 Extra 仍等于本次写入值时恢复。

设置页互斥执行测试和保存，拒绝并发保存。密钥变更后若偏好写入失败，尝试恢复原凭据。凭据和偏好由两个存储系统管理，无法保证跨系统原子性，异常后需重新核对。

## 凭据及响应边界

首次使用默认关闭自动翻译。已有偏好保留原选择。保存与发送共用校验逻辑，按规范化字段名递归检查额外参数，拒绝疑似凭据的路径段。响应按字节累计，最多 2 MiB，缺少读取器时停止。固定白名单额外包含仓库根目录的 MIT 许可，详见[第三方与权属说明](../THIRD_PARTY_NOTICES.md)。
