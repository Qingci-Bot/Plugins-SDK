# 会话阶梯、状态与限流

复杂交互往往无法在单条消息内完成。SDK 提供 **会话阶梯（`Session`）**、**TTL 会话状态（`session_state`）** 与 **用户级限流器（`RateLimiter`）** 三套组件。

---

## 1. 会话阶梯（`Session`）

`Session` 借鉴 NoneBot2 的多轮交互控制流：handler 通过 `ctx.session` 发送中间提示并挂起等待同会话的下一条消息，宿主在续接时自动重绑发送通道并保留挂载在 `ctx.session` 上的跨轮状态。

| 方法 | 行为 | 返回类型 |
| --- | --- | --- |
| `await session.send(text)` | 发送文本，handler 继续往下执行 | `None` |
| `await session.pause(text=None)` | 发送提示（可选）并抛出 `PauseException`，挂起等待下一条消息 | `NoReturn` |
| `await session.reject(text=None)` | 发送提示（可选）并抛出 `RejectException`，拒绝当前输入并继续等待 | `NoReturn` |
| `await session.finish(text=None)` | 发送提示（可选）并抛出 `FinishException`，结束本轮阶梯 | `NoReturn` |

> `pause()`、`reject()`、`finish()` 均标注为 `typing.NoReturn`：静态类型检查器（`mypy` / Pyright）能够识别其后的不可达分支并自动收窄变量类型。

```python
from qingci_plugin_sdk import (
    FinishException,
    MatcherContext,
    PauseException,
    RejectException,
    Session,
    on_command,
)


@on_command("register", description="多轮注册向导")
async def register_wizard(ctx: MatcherContext) -> None:
    session = ctx.session
    if session is None:
        return

    step = getattr(session, "step", 0)
    if step == 0:
        session.step = 1
        await session.send("开始注册向导（输入「取消」可退出）")
        await session.pause("第 1 步：请输入你的昵称")

    text = ctx.plain_text.strip()
    if text == "取消":
        await session.finish("已取消注册")

    if step == 1:
        if len(text) < 2:
            await session.reject("昵称至少 2 个字，请重新输入")
        session.nickname = text
        session.step = 2
        await session.pause("第 2 步：请输入你的年龄（数字）")

    if not text.isdigit():
        await session.reject("年龄必须是数字，请重新输入")

    await session.finish(f"注册成功！昵称：{session.nickname}，年龄：{text}")


# 独立单测时可直接构造无宿主的 Session（send_fn=None 仅触发控制流异常）
_ = (Session, PauseException, FinishException, RejectException)
```

---

## 2. TTL 会话状态（`session_state`）

宿主在 `self.session_state` 与 `ctx.session_state` 上注入带 TTL 的键值存储，适合在普通非阶梯命令间共享短期上下文（如冷却标记、分页游标、临时草稿）：

- 按会话粒度隔离，过期自动清理；
- 如需持久化跨重启数据，请写入 `self.data_dir` 目录或使用宿主 `self.db`。

---

## 3. 用户级限流器（`RateLimiter`）

SDK 内置零依赖的内存限流器 `RateLimiter`，支持**每日调用上限** + **最小冷却间隔**，内部以 `OrderedDict` 维护 LRU 顺序并在触顶时 O(1) 淘汰最久未活跃用户（被拒绝的新用户不会写入表，也不会驱逐已有用户的记录）：

```python
from qingci_plugin_sdk import RateLimiter

limiter = RateLimiter(daily_limit=20, cooldown_seconds=5, max_entries=10000)

ok, reason = limiter.check("10001")
if not ok:
    print("被限流：", reason)

# 定期清理超过 7 天未活跃的条目
removed = limiter.cleanup(inactive_days=7)
```

如果直接使用宿主全局限流策略，只需在 Matcher 规则中组合 `rate_limit()` 即可（管理员自动豁免）。
