# Qingci-Bot Plugins-SDK

> **代码托管**：本项目以 [GitHub](https://github.com/Qingci-Bot/Plugins-SDK) 为唯一仓库；贡献与提 PR 一律以 GitHub 为准。

> **版权与授权**：本仓库（与 [Qingci-Bot-CE](https://github.com/Qingci-Bot/Qingci-Bot-CE)）原为 **[Zhou Zhe (aka luoqingci)](https://github.com/luoqingciya)** 的个人项目，版权完整、排他地归其个人所有；[Qingci-Bot](https://github.com/Qingci-Bot) 组织获永久、不可撤销的 GPLv3 使用 / 修改 / 分发许可及维权授权，负责持续维护，**不是共同版权人**。完整授权文本见 [NOTICE](./NOTICE)。

**零运行时依赖**的 Qingci-Bot 插件开发工具包与独立工作区，同时作为主项目 [Qingci-Bot-CE](https://github.com/Qingci-Bot/Qingci-Bot-CE) 插件协议层的**唯一来源**：`PluginBase`、`Matcher`、`Rule`、`Permission`、`MessageContext`、OneBot 12 消息段、类型化事件、`Session`、`@llm_tool`、`I18n` 与媒体解析均在此定义，主项目通过 `bot/plugin/protocol/` 薄转发，内置插件与外部插件共用完全一致的 API。

---

## 核心特性

- **零依赖、完整类型标注**：仅依赖 Python 3.10+ 标准库，内置 PEP 561 `py.typed`，IDE 补全与 `mypy` 开箱即用
- **OneBot 12 统一模型**：屏蔽 OneBot 11/12、Telegram、QQ 官方机器人平台差异，支持非数字 OpenID 与 CQ 码自动归一
- **声明式匹配与会话阶梯**：`Matcher` / `Rule`（`&` / `|` / `~`）/ `Permission` 自由组合，`Session`（`send` / `pause` / `finish` / `reject`）支持多轮交互
- **LLM 原生协作**：`@llm_tool` 自动从函数签名与类型注解推断 JSON Schema，轻松注册 Function Calling 工具；`resolve_images` 并发解析多模态图片并内置魔数校验
- **生态配套完善**：支持插件级配置、导出/导入、中间件、多语言 `I18n`（含 `fallback_locale`）、Web 页面与 API 注册

---

## 5 分钟上手

```bash
# 安装 PyPI 正式包（推荐）
uv add qingci-plugin-sdk

# 或克隆本工作区做本地开发
git clone https://github.com/Qingci-Bot/Plugins-SDK.git
cd Plugins-SDK
uv venv && uv pip install -e .
```

复制 `plugins/_template` 为 `plugins/hello`，编辑 `plugins/hello/__init__.py`：

```python
from qingci_plugin_sdk import MatcherContext, PluginBase, llm_tool, on_command


@on_command("hello", aliases=("hi", "你好"), description="跨平台问候")
async def handle_hello(ctx: MatcherContext) -> str:
    return f"你好 {ctx.sender_name or ctx.user_id}，来自 {ctx.platform}！"


@llm_tool(description="向指定用户生成一句定制问候语")
def greet_user(username: str, excited: bool = False) -> str:
    mark = "！" if excited else "。"
    return f"欢迎 {username} 使用 Qingci-Bot CE{mark}"


class HelloPlugin(PluginBase):
    name = "hello"
    version = "0.1.0"
    description = "我的第一个 Qingci-Bot 插件"

    async def on_load(self) -> None:
        pass

    async def on_unload(self) -> None:
        pass
```

将 `plugins/hello` 复制到主项目 `Qingci-Bot-CE` 的 `plugins/` 目录即可自动加载（支持开发期热重载）。

---

## 文档导航

完整索引见 [docs/README.md](docs/README.md)：

| 分区 | 文档 | 内容 |
| --- | --- | --- |
| **入门** | [快速上手](docs/guide/getting-started.md) | 环境准备、第一个插件、模板说明与宿主运行 |
| **核心指南** | [匹配器、规则与权限](docs/guide/matchers-and-rules.md) | `Matcher` 工厂、`Rule` 组合、`Permission`、别名/子指令/类型化参数 |
| **核心指南** | [消息段、事件与多模态](docs/guide/messages-and-events.md) | `MessageContext`、OneBot 12 消息段、类型化事件、并发图片解析 |
| **核心指南** | [会话阶梯、状态与限流](docs/guide/sessions-and-state.md) | 多轮交互 `Session`、`session_state`、`RateLimiter` |
| **进阶能力** | [进阶能力与宿主集成](docs/guide/advanced.md) | 生命周期、配置、导出、中间件、`@llm_tool`、`I18n`、Web 页面/API |
| **API 参考** | [完整 API 速查](docs/reference/api.md) | 包级 `__all__` 全量清单与核心签名速查 |
| **维护与发布** | [插件发布与 FAQ](docs/contributing/publishing-plugins.md) | 上架插件市场、打包分发与排障 FAQ |
| **维护与发布** | [项目结构规范](docs/contributing/project-structure.md) · [编码与发版规范](docs/contributing/coding-standards.md) | 仓库边界、质量门禁、PyPI Trusted Publishing 发版流程 |

其它治理文档：[贡献指南](CONTRIBUTING.md) · [安全策略](SECURITY.md) · [变更记录](CHANGELOG.md) · [PyPI 包页面](https://pypi.org/project/qingci-plugin-sdk/)（唯一分发渠道；GitHub Releases 已停用）。

---

## 许可证

[GPL-3.0-or-later](LICENSE)。

> 本仓库（Plugins-SDK）为纯 GPLv3 许可；主项目 [Qingci-Bot-CE](https://github.com/Qingci-Bot/Qingci-Bot-CE) 另依 GPLv3 第 7 条在其 NOTICE 中声明了附加条款（保留声明 / 修改版须改名 / 不得暗示背书），分发主项目时以主项目 NOTICE 为准。
>
> 所有源码文件均带 `Copyright (C) 2026 Zhou Zhe (aka luoqingci)` 与 `SPDX-License-Identifier: GPL-3.0-or-later` 声明，由 `scripts/license_headers.py --check` 在 CI 中校验；新增源码文件请运行 `--fix` 补齐。
