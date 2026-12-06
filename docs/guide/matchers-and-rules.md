# 匹配器、规则与权限

Qingci-Bot Plugins-SDK 借鉴 NoneBot2 的声明式设计，由 **Matcher（匹配器）**、**Rule（规则）**、**Permission（权限）** 共同决定一条事件由哪个 handler 处理。

---

## 1. Matcher 工厂函数

| 工厂函数 | 匹配事件 | 典型用途 |
| --- | --- | --- |
| `on_command(cmd, ...)` | 消息 | 命令触发（自动剥离前导 `/`），支持 `aliases`、`subcommands`、`args_schema`、`hidden_in_help` |
| `on_startswith(prefix, ...)` | 消息 | 前缀匹配（同样剥离一个前导 `/`），剩余内容写入 `ctx.args` |
| `on_keyword(keywords, ...)` | 消息 | 词边界关键词触发（多关键词预编译为单条正则） |
| `on_message(rule=..., ...)` | 消息 | 通用消息匹配，配合自定义 `Rule` 组合 |
| `on_notice(rule=..., ...)` | 通知 | 入群、退群、禁言、撤回、戳一戳、消息编辑等通知事件 |
| `on_request(rule=..., ...)` | 请求 | 加好友 / 加群请求审批（返回 `True` 同意 / `False` 拒绝 / `None` 忽略） |

### 通用参数

- `priority: int = 1`：优先级，**数值越小越先执行**；
- `block: bool = True`：命中后是否阻断更低优先级的 Matcher 继续执行；
- `temp: bool = False`：一次性匹配器，触发一次后自动移除；
- `description: str = ""`：命令说明，供宿主 `/help` 卡片与 Web UI「命令管理」展示。

### `on_command` 增强能力

```python
from qingci_plugin_sdk import ADMIN, MatcherContext, on_command


async def ban_handler(ctx: MatcherContext) -> str:
    return f"已处理封禁参数：{ctx.args}"


async def unban_handler(ctx: MatcherContext) -> str:
    return f"已处理解封参数：{ctx.args}"


# 1) 别名 + 子指令 + 权限
@on_command(
    "admin",
    aliases=("管理",),
    permission=ADMIN,
    subcommands={"ban": ban_handler, "unban": unban_handler},
    description="群管理指令",
)
async def admin_root(ctx: MatcherContext) -> str:
    return "可用子指令：/admin ban <uid> | /admin unban <uid>"


# 2) 类型化参数（宿主按 args_schema 解析并注入形参）
@on_command(
    "weather",
    args_schema={"city": str, "days": int},
    description="查询天气预报",
)
async def weather_cmd(ctx: MatcherContext, city: str = "北京", days: int = 1) -> str:
    return f"{city} 未来 {days} 天天气"


# 3) 隐藏内部调试命令（不在 /help 展示）
@on_command("debug_ping", hidden_in_help=True)
async def debug_ping(ctx: MatcherContext) -> str:
    return "pong"
```

---

## 2. 规则系统（`Rule`）

`Rule` 支持 `&`（AND）、`|`（OR）、`~`（NOT）任意组合：

- 任一 checker 抛异常时安全回退 `False` 并记录 `WARNING`；
- `|` 左侧未通过时自动还原 `ctx` 快照，避免污染右侧判定；
- `~` 取反判定同样自动还原 `ctx` 快照，不会泄漏内部 checker 修改过的 `ctx.command` / `ctx.subcommand` / `ctx.args`。

### 内置规则工厂

| 工厂 | 说明 | 写入 `ctx` 字段 |
| --- | --- | --- |
| `command(cmd)` | 命令匹配（自动剥离前导 `/`） | `ctx.command`、`ctx.args` |
| `subcommand(parent, sub)` | 与 `command()` 组合匹配子指令 | `ctx.subcommand`、`ctx.command`、`ctx.args` |
| `startswith(prefix)` | 前缀匹配（剥离一个前导 `/`） | `ctx.args` |
| `endswith(suffix)` | 后缀匹配 | — |
| `fullmatch(text)` | 完全匹配（内部 `frozenset` O(1) 查找） | — |
| `contains(keyword)` | 子串包含 | — |
| `keyword(*kws)` | 词边界关键词匹配（单正则扫描） | — |
| `regex(pattern, flags=0)` | 正则匹配 | `ctx.match` |
| `to_me()` | `@Bot` 或私聊消息 | — |
| `is_private()` / `is_group()` | 私聊 / 群聊消息 | — |
| `rate_limit()` | 触发宿主限流检查（管理员自动豁免） | — |

```python
from qingci_plugin_sdk import (
    MatcherContext,
    Rule,
    contains,
    endswith,
    fullmatch,
    is_group,
    is_private,
    keyword,
    on_keyword,
    on_message,
    on_startswith,
    rate_limit,
    regex,
    to_me,
)


@on_message(rule=to_me() & regex(r"^掷骰子\s*(\d+)?$") & rate_limit(), priority=5)
async def roll_dice(ctx: MatcherContext) -> str:
    sides = int(ctx.match.group(1)) if ctx.match and ctx.match.group(1) else 6
    return f"投掷 {sides} 面骰子"


@on_startswith("翻译", rule=is_group() | is_private())
async def translate_cmd(ctx: MatcherContext) -> str:
    return f"待翻译文本：{ctx.args}"


@on_keyword(("早安", "晚安"), rule=~contains("测试") & ~endswith("？"))
async def greet_kw(ctx: MatcherContext) -> str:
    return "你也一样！"


# 自定义异步规则
async def _non_empty(bot, event: dict, ctx) -> bool:
    return bool(ctx.plain_text.strip())


custom_rule = Rule(_non_empty) & (fullmatch(("ping", "状态")) | keyword("健康"))
```

---

## 3. 权限系统（`Permission`）

`Permission` 同样支持 `&` / `|` / `~` 组合与可读标签生成（`describe_permission(perm)`）。

| 权限对象 / 工厂 | 含义 |
| --- | --- |
| `EVERYONE` / `MEMBER` | 所有人可用 |
| `SUPERUSER` | 仅超级管理员（自动兼容 `int` / `str` ID 比较） |
| `ADMIN` | 管理员（包含 `super_admin` 与 `admin_users`，兼容 `int` / `str`） |
| `PRIVATE` / `GROUP` | 仅私聊 / 仅群聊 |
| `USER(ids)` | 指定用户 ID 列表（内部 `frozenset` O(1) 判断） |
| `GROUP_MEMBER(ids)` | 指定群号列表的群聊成员 |

```python
from qingci_plugin_sdk import (
    ADMIN,
    EVERYONE,
    GROUP,
    GROUP_MEMBER,
    MEMBER,
    PRIVATE,
    SUPERUSER,
    USER,
    Permission,
    describe_permission,
)

# 组合权限：仅管理员在私聊，或指定白名单用户
strict_perm = (ADMIN & PRIVATE) | USER(["10001", "OPENID_VIP"])
group_only = GROUP & GROUP_MEMBER([20001, 20002]) & ~USER("99999")
assert describe_permission(strict_perm)
assert describe_permission(Permission(lambda b, e, c: True)) == "CUSTOM"
```

---

## 4. 模块级收集栈（宿主集成机制）

模块级装饰器（`@on_command` 等）在插件模块导入期间通过 `begin_module_collection()` / `end_module_collection()` 自动收集到当前插件。收集栈底层基于 `contextvars.ContextVar` 实现，**天然隔离多线程与并发 `asyncio` 任务**，并支持嵌套加载。

若插件在 `on_load()` 内动态创建 `Matcher`，请显式追加到 `self.matchers`：

```python
from qingci_plugin_sdk import Matcher, MatcherContext, PluginBase, on_command


class DynamicPlugin(PluginBase):
    name = "dynamic"

    async def on_load(self) -> None:
        self.matchers = self.matchers or []

        @on_command("dyn")
        async def dyn_cmd(ctx: MatcherContext) -> str:
            return "动态注册命令"

        assert isinstance(dyn_cmd, Matcher)
        self.matchers.append(dyn_cmd)

    async def on_unload(self) -> None:
        pass
```
