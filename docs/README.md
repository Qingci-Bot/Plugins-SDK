# Qingci-Bot Plugins-SDK 文档中心

按阅读目标分为三大分区，建议新开发者按顺序阅读 **开发指南**，查询签名时查阅 **API 参考**，参与 SDK 仓库本身维护时查阅 **参与贡献**。

---

## 一、开发指南（`guide/`）

1. [快速上手](guide/getting-started.md) — 安装 SDK、复制模板、写出第一个跨平台插件并在宿主中运行
2. [匹配器、规则与权限](guide/matchers-and-rules.md) — `on_command` / `on_message` / `on_startswith` / `on_keyword` / `on_notice` / `on_request`、`Rule` 布尔组合、`Permission` 鉴权与命令增强
3. [消息段、事件与多模态](guide/messages-and-events.md) — `MessageContext`、OneBot 12 消息段（`Message` / `MessageSegment` / CQ 码）、类型化通知与请求事件、并发图片解析与魔数校验
4. [会话阶梯、状态与限流](guide/sessions-and-state.md) — 多轮交互 `Session`（`send` / `pause` / `finish` / `reject`）、TTL 会话状态与用户级 `RateLimiter`
5. [进阶能力与宿主集成](guide/advanced.md) — 生命周期钩子、`plugin_config`、插件间 `export` / `require`、中间件、`@llm_tool`（自动 Schema 推断）、`I18n` 多语言、`register_page` / `register_api` 与 `plugin.json`

## 二、API 参考（`reference/`）

- [完整 API 参考](reference/api.md) — 包级 `__all__` 全量导出清单、模块映射与核心类/函数速查表

## 三、插件发布与仓库维护（`contributing/`）

- [插件发布与 FAQ](contributing/publishing-plugins.md) — 本地部署到 Qingci-Bot-CE、上架插件市场与常见问题排查
- [项目结构规范](contributing/project-structure.md) — 仓库目录职责、产物归属与 wheel 打包边界
- [编码规范与发版流程](contributing/coding-standards.md) — 类型与命名规范、提交前检查与 PyPI Trusted Publishing 自动发版

---

## 文档一致性保障

仓库内所有 Markdown 文档（`README.md` 与 `docs/**/*.md`）中的 `python` 代码块均由 `tests/test_docs.py` 自动校验：

- 每个 `python` 代码块必须通过 `ast.parse()` 语法解析；
- 所有 `from qingci_plugin_sdk... import ...` 引用的符号必须真实存在；
- `qingci_plugin_sdk.__all__` 的每个导出符号必须在文档中被提及，且文档声明的导出项数与实际一致。
