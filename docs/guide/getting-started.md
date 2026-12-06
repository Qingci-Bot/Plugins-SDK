# 快速上手

本指南帮助你在 5 分钟内完成开发环境搭建、编写第一个跨平台插件，并放入主项目 [Qingci-Bot-CE](https://github.com/Qingci-Bot/Qingci-Bot-CE) 运行。

---

## 1. 环境准备

- **Python 3.10+**（推荐 3.12）
- **[uv](https://docs.astral.sh/uv/)**（推荐）或 `pip`
- 任意代码编辑器（VS Code / PyCharm 等，SDK 内置 `py.typed`，自动提供完整类型补全）

---

## 2. 安装 SDK

### 方式 A：独立插件项目直接安装 PyPI 包（推荐）

```bash
mkdir my-qingci-plugin && cd my-qingci-plugin
uv init
uv add qingci-plugin-sdk
```

### 方式 B：克隆本工作区（含模板与完整测试）

```bash
git clone https://github.com/Qingci-Bot/Plugins-SDK.git
cd Plugins-SDK
uv sync --extra dev
```

验证安装：

```bash
uv run python -c "import qingci_plugin_sdk as sdk; print(sdk.__version__)"
```

---

## 3. 从模板创建第一个插件

在工作区根目录复制模板目录 `plugins/_template/`：

```bash
# Linux / macOS
cp -r plugins/_template plugins/hello

# Windows (PowerShell)
Copy-Item -Recurse plugins\_template plugins\hello
```

打开 `plugins/hello/__init__.py`，编写一个最简插件：

```python
from qingci_plugin_sdk import MatcherContext, PluginBase, on_command


@on_command("hello", aliases=("你好", "hi"), description="发送问候")
async def handle_hello(ctx: MatcherContext) -> str:
    target = ctx.args or ctx.sender_name or str(ctx.user_id)
    return f"你好，{target}！"


class HelloPlugin(PluginBase):
    name = "hello"
    version = "0.1.0"
    author = "your-name"
    description = "示例问候插件"
    category = "fun"

    async def on_load(self) -> None:
        # 可在此初始化资源、注册定时任务或调用 self.register_page / register_api
        pass

    async def on_unload(self) -> None:
        # 插件卸载时释放资源
        pass
```

### 关键概念速览

1. **必须继承 `PluginBase` 并实现 `on_load` / `on_unload`**：宿主加载模块时自动查找唯一的 `PluginBase` 子类并实例化。
2. **模块级装饰器优先**：在模块顶层使用 `@on_command` / `@on_message` / `@llm_tool` 时，宿主在导入模块期间自动通过收集器绑定到该插件；也可在 `on_load()` 内手动追加到 `self.matchers`。
3. **返回值即回复**：Matcher handler 返回 `str`（或消息段列表）时宿主自动路由回复到原消息平台（OneBot 11/12 / Telegram / QQ 官方机器人）；返回 `None` 表示不回复。

---

## 4. 放到主项目运行

把插件目录复制到 `Qingci-Bot-CE` 实例的 `plugins/` 目录下：

```bash
# 示例：复制到默认实例目录
cp -r plugins/hello /path/to/Qingci-Bot-CE/instances/default/plugins/hello
```

- 若已开启开发期热重载（`hot_reload.enabled: true`），保存文件后自动生效；
- 否则在 Web 管理端「插件管理」点击重载或重启 Bot 即可看到插件上线。

下一步建议阅读：[匹配器、规则与权限](matchers-and-rules.md)。
