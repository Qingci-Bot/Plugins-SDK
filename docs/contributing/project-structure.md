# 项目结构规范

## 1. 仓库定位

`Plugins-SDK` 是 **Qingci-Bot 插件协议层的唯一来源**，以零运行时依赖的独立 PyPI 包 `qingci-plugin-sdk` 分发，同时提供面向插件作者的模板与文档工作区。

---

## 2. 目录总览

```text
Plugins-SDK/
├── qingci_plugin_sdk/     # SDK 源码包（唯一进入 wheel 的目录，含 py.typed）
│   ├── __init__.py        # 顶层导出（__all__）与唯一版本号 __version__
│   ├── base.py            # PluginBase / PluginStatus
│   ├── context.py         # MessageContext
│   ├── events.py          # Notice/Request 类型化事件与 v11<->v12 翻译
│   ├── i18n.py            # 多语言翻译器（分桶缓存 + fallback）
│   ├── llm_tool.py        # @llm_tool 装饰器、自动 Schema 推断与 ContextVar 收集栈
│   ├── matcher.py         # Matcher / MatcherContext / on_* 工厂与 ContextVar 收集栈
│   ├── media.py           # 多模态图片并发解析与本地魔数校验
│   ├── paths.py           # app_root / data_root / set_data_root
│   ├── permission.py      # Permission 组合与内置权限常量
│   ├── ratelimit.py       # OrderedDict LRU 用户级限流器
│   ├── rule.py            # Rule 组合与内置规则工厂
│   ├── segments.py        # OneBot 12 Message / MessageSegment 与 CQ 码解析
│   ├── session.py         # Session 多轮阶梯与控制流异常
│   └── py.typed           # PEP 561 类型标记
├── plugins/               # 插件开发工作区与 _template 模板（不进 wheel）
├── tests/                 # 单元测试、契约测试、文档一致性与许可证头测试
├── docs/                  # 分区文档（guide / reference / contributing）
├── scripts/               # 维护脚本（license_headers.py 等）
├── pyproject.toml         # 构建配置、工具门禁与版本动态绑定
└── uv.lock                # 锁定开发依赖（仅允许官方 PyPI 源）
```

---

## 3. 打包与产物边界

- `pyproject.toml` 通过 `[tool.setuptools.packages.find]` 严格限定 `include = ["qingci_plugin_sdk*"]`；
- `tests/` 与 `plugins/`（含 `_template`）**严禁进入 wheel**，否则会在下游 `site-packages` 中污染顶层 `plugins` 命名空间，与宿主插件目录冲突（CI `build` 作业自动校验）；
- 构建产物（`dist/`、`build/`、`*.egg-info`）均列入 `.gitignore`，禁止提交入库。
