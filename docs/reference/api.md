# 完整 API 参考

包级导出统一声明在 `qingci_plugin_sdk.__all__`（当前 85 项），所有符号均可直接从顶层包 `qingci_plugin_sdk` 导入，也可按子模块导入。

---

## 1. 导出符号分类总览

| 分组 | 导出符号 |
| --- | --- |
| **版本与基础** | `__version__`、`PluginBase`、`PluginStatus`、`MessageContext`、`I18n` |
| **Matcher 匹配器** | `Matcher`、`MatcherContext`、`on_message`、`on_command`、`on_startswith`、`on_keyword`、`on_notice`、`on_request`、`begin_module_collection`、`end_module_collection` |
| **Rule 规则** | `Rule`、`startswith`、`endswith`、`fullmatch`、`contains`、`regex`、`command`、`subcommand`、`to_me`、`is_private`、`is_group`、`keyword`、`rate_limit` |
| **Permission 权限** | `Permission`、`EVERYONE`、`SUPERUSER`、`ADMIN`、`PRIVATE`、`GROUP`、`MEMBER`、`USER`、`GROUP_MEMBER`、`describe_permission` |
| **消息段（OneBot 12）** | `SegmentType`、`MessageSegment`、`Message`、`parse_cq_string`、`normalize_v11_segment`、`to_v11_segment`、`segments_to_v11`、`segments_to_v12` |
| **类型化事件** | `NoticeEvent`、`GroupIncreaseNotice`、`GroupDecreaseNotice`、`GroupBanNotice`、`GroupAdminNotice`、`GroupRecallNotice`、`FriendRecallNotice`、`FriendAddNotice`、`GroupUploadNotice`、`PokeNotice`、`FriendPokeNotice`、`GroupLuckyKingNotice`、`GroupHonorChangeNotice`、`GroupCardNotice`、`GroupEssenceNotice`、`GroupSignInNotice`、`MessageEditedEvent`、`RequestEvent`、`FriendRequestEvent`、`GroupRequestEvent`、`parse_event`、`parse_notice_event`、`parse_request_event`、`parse_v12_event`、`translate_v11_event`、`detail_type_to_notice_type`、`notice_type_to_detail_type` |
| **LLM 工具** | `LlmToolSpec`、`llm_tool`、`begin_tool_collection`、`end_tool_collection` |
| **会话阶梯** | `Session`、`PauseException`、`FinishException`、`RejectException` |
| **限流与媒体** | `RateLimiter`、`resolve_image`、`resolve_images`、`DEFAULT_MAX_BYTES` |

> 另有宿主集成专用子模块 `qingci_plugin_sdk.paths`（提供 `app_root()`、`data_root()`、`set_data_root(path)`），供主项目将插件 `data_dir` 重定向到实例隔离目录。

---

## 2. 常用导入模板

```python
from qingci_plugin_sdk import (
    ADMIN,
    DEFAULT_MAX_BYTES,
    EVERYONE,
    GROUP,
    GROUP_MEMBER,
    MEMBER,
    PRIVATE,
    SUPERUSER,
    USER,
    I18n,
    LlmToolSpec,
    Matcher,
    MatcherContext,
    Message,
    MessageContext,
    MessageSegment,
    Permission,
    PluginBase,
    PluginStatus,
    RateLimiter,
    Rule,
    SegmentType,
    Session,
    command,
    contains,
    describe_permission,
    endswith,
    fullmatch,
    is_group,
    is_private,
    keyword,
    llm_tool,
    on_command,
    on_keyword,
    on_message,
    on_notice,
    on_request,
    on_startswith,
    rate_limit,
    regex,
    resolve_image,
    resolve_images,
    startswith,
    subcommand,
    to_me,
)
```

---

## 3. 核心签名速查

### `on_command`

```python
from qingci_plugin_sdk import ADMIN, MatcherContext, on_command


@on_command(
    "demo",
    permission=ADMIN,
    priority=1,
    block=True,
    temp=False,
    description="命令描述（展示在 /help）",
    aliases=("示例", "d"),
    args_schema={"target": str, "count": int},
    hidden_in_help=False,
)
async def demo_cmd(ctx: MatcherContext, target: str = "", count: int = 1) -> str:
    return f"{target} x {count}"
```

### `resolve_image` / `resolve_images`

- `resolve_image(connection, ref, *, max_bytes=DEFAULT_MAX_BYTES, timeout=15.0, allow_local_files=True) -> str | None`
- `resolve_images(connection, refs, *, max_bytes=DEFAULT_MAX_BYTES, max_count=4, timeout=15.0, allow_local_files=True) -> list[str]`

### `I18n`

- `I18n(locale="zh-CN", translations=None, *, fallback_locale="zh-CN")`
- `i18n.load_dir(directory, locale=None) -> bool`
- `i18n.set(key, value, *, locale=None) -> None`
- `i18n.t(key, **kwargs) -> str`（等价于 `i18n(key, **kwargs)`）
