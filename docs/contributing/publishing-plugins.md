# 插件发布与常见问题（FAQ）

---

## 1. 部署到主项目运行

将开发完成的插件目录（包含 `__init__.py` 与可选的 `plugin.json`、`i18n/`、`web/`）复制到 `Qingci-Bot-CE` 实例的 `plugins/` 目录：

```bash
# Linux / macOS
cp -r plugins/my_plugin /path/to/Qingci-Bot-CE/instances/default/plugins/my_plugin

# Windows (PowerShell)
Copy-Item -Recurse plugins\my_plugin C:\path\to\Qingci-Bot-CE\instances\default\plugins\my_plugin
```

若插件依赖第三方 Python 包，请在 `plugin.json` 的 `requirements` 字段声明（宿主开启 `auto_install_plugin_deps` 时会在安装/加载时自动安装）。

---

## 2. 上架到插件市场

1. 完善 `plugin.json` 元数据（`name`、`title`、`version`、`description`、`author`、`tags`、`requirements`、`min_python` 等）；
2. 将插件托管到公开 Git 仓库，并在 [Plugin-Market](https://github.com/Qingci-Bot/Plugin-Market) 提交索引 PR；
3. 用户即可在 Qingci-Bot CE Web UI 的「插件管理 → 插件市场」中搜索并一键安装/更新。

---

## 3. 常见问题（FAQ）

### Q: 改了代码但 Bot 没有生效？
- 确认 `config.yaml` 中 `hot_reload.enabled` 已开启，或在 Web UI「插件管理」点击对应插件的「重载」按钮。

### Q: 加载提示 `PluginBase subclass not found`？
- 插件入口 `__init__.py` 必须定义一个继承自 `PluginBase` 的类，并实现 `async def on_load(self)` 与 `async def on_unload(self)`。

### Q: `@llm_tool` 装饰在插件方法上不生效？
- `@llm_tool` 仅用于**模块级自由函数**（宿主按 `handler(**args)` 零参调用）。类方法会被拒绝收集并输出 `WARNING`，如需绑定实例方法，请在 `on_load` 中调用 `self.tool_registry.register(handler=self.my_method, ...)`。

### Q: 为什么 `self.llm` / `self.scheduler` 在独立单测时是 `None`？
- 这些属性由主项目宿主在加载插件时注入。独立单测时可手动注入 Mock/替身对象，或使用无宿主 `Session(send_fn=None)` 测试多轮控制流。

### Q: 编辑器提示 `ctx.session` 可能为 `None`？
- `MatcherContext.session` 在非消息事件或独立构造时可为 `None`。在 handler 开头写 `if ctx.session is None: return` 即可完成类型收窄；同时 `pause` / `finish` / `reject` 已标注为 `NoReturn`，其后代码无需额外判空。

### Q: 模板目录 `plugins/_template/` 会被宿主加载吗？
- 不会。以下划线 `_` 开头的目录会被宿主插件发现机制自动跳过，且 SDK 构建 wheel 时已排除 `plugins/` 与 `tests/`。
