# 进阶能力与宿主集成

本文介绍 `PluginBase` 提供的生命周期钩子、插件级配置、依赖导出、中间件、`@llm_tool`、`I18n` 多语言以及 Web 管理页 / API 注册。

---

## 1. 生命周期与状态（`PluginStatus`）

插件状态流转：`LOADING → LOADED → DISABLED ↔ LOADED → UNLOADING`（加载异常时进入 `ERROR`）。

| 钩子 | 触发时机 |
| --- | --- |
| `on_load()` | **必须实现**，插件加载时初始化资源、导出接口、注册页面/API |
| `on_unload()` | **必须实现**，插件卸载或重载前释放资源 |
| `on_enable()` / `on_disable()` | 插件在 Web UI 启用/禁用时触发（不走 `on_load`/`on_unload`） |
| `on_startup()` / `on_shutdown()` | Bot 启动完成后 / 停止前调用（异常隔离） |
| `on_bot_connect()` | 协议端建立或重连反向 WebSocket 时触发 |
| `on_metaevent(event)` | 收到心跳等元事件时的旁路通知（忽略返回值） |

> `on_message` / `on_notice` / `on_request` 三个旧式方法钩子已弃用（覆写时在类创建阶段记录 `WARNING`），新插件请统一使用 Matcher 工厂函数。

---

## 2. 插件数据目录、配置与依赖导出

- **数据目录**：`self.data_dir` 返回 `data_root()/plugins/<name>/`（自动创建并按 `(root, name)` 缓存），卸载默认保留、仅宿主「彻底删除（purge）」时清理。
- **插件级配置**：在插件类内定义 `Config`（pydantic `BaseModel` 风格），宿主自动从 `config.yaml` 的 `plugins.<name>` 加载到 `self.plugin_config`，并在 Web UI「插件管理 → 配置」自动生成可视化表单。
- **插件间协作**：通过类属性 `require = ["other_plugin>=1.0"]` 声明依赖，提供方在 `on_load` 调用 `self.export("key", obj)`，消费方调用 `self.get_exports("other_plugin")`。
- **中间件**：`self.register_before(fn)`（返回非 `None` 即拦截 handler 并作为回复）与 `self.register_after(fn)`（可改写 handler 返回值）。

---

## 3. 插件级 LLM 工具（`@llm_tool`）

使用 `@llm_tool` 装饰**模块级自由函数**，宿主加载插件时通过 `begin_tool_collection()` / `end_tool_collection()` 自动收集并注册到全局 `ToolRegistry`（工具名自动加 `<plugin_name>_` 前缀）。

- **自动 JSON Schema 推断**：当省略 `parameters` 时，SDK 自动通过 `inspect.signature` + `get_type_hints` 生成标准 JSON Schema（支持 `str`、`int`、`float`、`bool`、`list[T]`、`dict`、`T | None` 与 `required` / `default`）；
- **显式 Schema 覆盖**：如需字段级 `description` 或复杂枚举约束，可显式传入 `parameters={...}`；
- **类方法防误用**：模块级类内方法会被拒绝收集并记录 `WARNING`（插件方法请用 `self.tool_registry.register(handler=self.method)`）。

```python
from qingci_plugin_sdk import LlmToolSpec, begin_tool_collection, end_tool_collection, llm_tool


# 方式 A：省略 parameters，自动从函数签名与类型注解推断 Schema
@llm_tool(description="查询指定城市天气")
def get_weather(city: str, days: int = 1, include_aqi: bool = False) -> str:
    return f"{city} 未来 {days} 天晴（AQI={include_aqi}）"


# 方式 B：显式声明完整 JSON Schema
@llm_tool(
    name="sum_numbers",
    description="计算两个整数之和",
    parameters={
        "type": "object",
        "properties": {
            "a": {"type": "integer", "description": "第一个加数"},
            "b": {"type": "integer", "description": "第二个加数"},
        },
        "required": ["a", "b"],
    },
)
def add(a: int, b: int) -> int:
    return a + b


_ = (LlmToolSpec, begin_tool_collection, end_tool_collection)
```

---

## 4. 国际化（`I18n`）

每个 `PluginBase` 实例自带 `self.i18n` 与便捷别名 `self._ = self.i18n.t`。翻译资源放在插件目录同级的 `i18n/<locale>.json` 中（宿主加载插件时自动加载并应用全局语言）。

`I18n` 支持**按 locale 分桶缓存**与 **`fallback_locale` 回退**（当前语言缺失 key 时先回退到 `fallback_locale`，再原样返回 key）：

```python
from qingci_plugin_sdk import I18n

i18n = I18n("en-US", {"hello": "Hello, {name}"}, fallback_locale="zh-CN")
i18n.set("only_zh", "仅中文回退文案", locale="zh-CN")

assert i18n.t("hello", name="Qingci") == "Hello, Qingci"
assert i18n.t("only_zh") == "仅中文回退文案"
```

---

## 5. Web 管理页面与 HTTP API

插件可在 `on_load()` 中向主项目 Web UI 注册专属管理页与接口：

```python
from qingci_plugin_sdk import PluginBase, PluginStatus


class DashboardPlugin(PluginBase):
    name = "my_dash"
    version = "1.0.0"

    async def on_load(self) -> None:
        # 自动探测插件同级 web/ 目录，入口显示在 Web UI 插件卡片上
        self.register_page("数据面板", icon="◈")

        # 挂载到 /api/plugin-web/my_dash/stats（自动复用宿主 API 鉴权）
        async def get_stats(request):
            return {"status": self.status.value, "ok": self.status == PluginStatus.LOADED}

        self.register_api("stats", get_stats, methods=["GET"], description="获取插件统计")

    async def on_unload(self) -> None:
        pass
```
