# 技术设计

src/bootstrap.js 管理启动与卸载、Notifier 事件、按条目去重的串行队列、接口调用、Extra 读写和展示。新增条目后延迟 1.8 秒处理，跟踪本次运行新增条目的修改。保存时避免自身通知循环，校验原文、译文及配置是否变化。

src/settings.xhtml 和 settings.js 提供配置面板。非密钥配置在 extensions.zhiyi.config，登录管理器按接口端点保存密钥。使用 HTTPS 或回环 HTTP，拒绝重定向。只取 message.content，剔除思考块，校验 title、abstract 两个字符串。厂商推理参数由用户指定。

译文字段为 titleTranslation 和 abstractTranslation。compactExtra 只改变显示，依赖 Zotero 11 的 DOM 选择器，升级时复测。插件 ID 为 zhiyi@local.zotero，更新地址为 .invalid 占位值。
