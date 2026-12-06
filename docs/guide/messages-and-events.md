# 消息段、事件与多模态

Qingci-Bot CE 内部统一采用 **OneBot 12** 事件与消息段模型，所有平台（OneBot 11 / OneBot 12 / Telegram / QQ 官方机器人）在入口完成归一化，插件代码无需关心底层协议差异。

---

## 1. 消息上下文（`MessageContext` / `MatcherContext`）

`MatcherContext` 继承自 `MessageContext`，在消息基础字段之上补充了匹配结果与宿主句柄：

- **标识字段**：`platform`（`"onebot"` / `"telegram"` / `"qq"` 等）、`type`、`detail_type`、`event_id`、`message_id`、`user_id`、`group_id`、`self_id`、`guild_id`、`channel_id`
- **内容字段**：`plain_text`（纯文本）、`raw_message`（可读原文）、`segments`（OneBot 12 段数组）、`at_list`、`is_at_bot`、`images`、`sender`、`sender_name`
- **匹配字段**（`MatcherContext`）：`command`、`subcommand`、`args`、`parsed_args`、`match`、`bot`、`plugin`、`matcher`、`session`、`session_state`、`event`
- **便捷方法**：`ctx.message`（返回 `Message` 容器）、`ctx.as_v12_segments()`、`ctx.as_v11_segments()`、`MessageContext.from_v12_event(raw)`、`MatcherContext.from_message_context(ctx, ...)`

---

## 2. OneBot 12 消息段（`Message` / `MessageSegment`）

所有消息段均为原生 `{type, data}` 字典，可直接作为发送接口参数：

```python
from qingci_plugin_sdk import (
    Message,
    MessageSegment,
    SegmentType,
    normalize_v11_segment,
    parse_cq_string,
    segments_to_v11,
    segments_to_v12,
    to_v11_segment,
)

msg = Message(
    [
        MessageSegment.reply("msg-001"),
        MessageSegment.mention("10001"),
        MessageSegment.text(" 请查收图片 "),
        MessageSegment.image("file-abc"),
        MessageSegment.mention_all(),
        MessageSegment.voice("voice-1"),
        MessageSegment.audio("audio-1"),
        MessageSegment.video("video-1"),
        MessageSegment.file("doc-1"),
        MessageSegment.location(39.9, 116.4, title="北京"),
    ]
)

assert msg.segments[2]["type"] == SegmentType.TEXT
plain = msg.extract_plain_text()
mentions = msg.mentions()
imgs = msg.images()
reply_info = msg.first_reply()

# v11 <-> v12 互转与 CQ 码解析（自动反转义 &amp; / &#91; / &#93; / &#44;）
v12_from_cq = parse_cq_string("[CQ:at,qq=10001] 看看[CQ:image,file=a&#44;b.png]")
v12_one = normalize_v11_segment({"type": "record", "data": {"file": "a.amr"}})
v11_one = to_v11_segment(v12_one)
v12_batch = segments_to_v12([{"type": "image", "data": {"file": "pic.png"}}])
v11_batch = segments_to_v11(v12_batch)
```

`Message.from_raw()` 会自动嗅探 OneBot 11 段格式（包含 `at` / `record` / `face` / `forward` / `reply(id)` 以及携带 `file`/`url` 但无 `file_id` 的媒体段）并归一为 v12 段。

---

## 3. 类型化事件（Notice / Request）

通过 `@on_notice()` / `@on_request()` 监听通知与请求事件，宿主会自动解析并按参数注解注入对应的 dataclass 子类：

- **通知事件基类与子类**：`NoticeEvent`、`GroupIncreaseNotice`、`GroupDecreaseNotice`、`GroupBanNotice`、`GroupAdminNotice`、`GroupRecallNotice`、`FriendRecallNotice`、`FriendAddNotice`、`GroupUploadNotice`、`PokeNotice`、`FriendPokeNotice`、`GroupLuckyKingNotice`、`GroupHonorChangeNotice`、`GroupCardNotice`、`GroupEssenceNotice`、`GroupSignInNotice`、`MessageEditedEvent`
- **请求事件基类与子类**：`RequestEvent`、`FriendRequestEvent`、`GroupRequestEvent`（未知请求类型安全回退到 `RequestEvent` 基类）
- **跨平台 ID 兼容**：`user_id`、`group_id`、`self_id`、`operator_id`、`target_id` 自动将数字字符串归一为 `int`（兼容 OneBot 11），同时原样保留 QQ 官方机器人等非数字 OpenID 字符串（`int | str`），不再归零。

```python
from qingci_plugin_sdk import (
    FriendAddNotice,
    FriendPokeNotice,
    FriendRecallNotice,
    FriendRequestEvent,
    GroupAdminNotice,
    GroupBanNotice,
    GroupCardNotice,
    GroupDecreaseNotice,
    GroupEssenceNotice,
    GroupHonorChangeNotice,
    GroupIncreaseNotice,
    GroupLuckyKingNotice,
    GroupRecallNotice,
    GroupRequestEvent,
    GroupSignInNotice,
    GroupUploadNotice,
    MatcherContext,
    MessageEditedEvent,
    NoticeEvent,
    PokeNotice,
    RequestEvent,
    detail_type_to_notice_type,
    notice_type_to_detail_type,
    on_notice,
    on_request,
    parse_event,
    parse_notice_event,
    parse_request_event,
    parse_v12_event,
    translate_v11_event,
)


@on_notice()
async def welcome_member(ctx: MatcherContext, event: GroupIncreaseNotice) -> str:
    return f"欢迎新成员 {event.user_id} 加入群 {event.group_id}！"


@on_request()
async def auto_approve_friend(ctx: MatcherContext, event: FriendRequestEvent) -> bool | None:
    if "暗号" in event.comment:
        return True
    return None


# 手动解析 / v11 -> v12 翻译工具（测试或自定义适配器场景）
v12_raw = translate_v11_event(
    {"post_type": "notice", "notice_type": "group_increase", "group_id": 100, "user_id": 200},
    impl="onebot11",
)
parsed = parse_v12_event(v12_raw)
assert isinstance(parsed, NoticeEvent)
assert parse_event("notice", v12_raw) is not None
assert isinstance(parse_notice_event(v12_raw), GroupIncreaseNotice)
assert isinstance(
    parse_request_event({"type": "request", "detail_type": "group"}), GroupRequestEvent
)
assert detail_type_to_notice_type("group_member_increase") == "group_increase"
assert notice_type_to_detail_type("group_increase") == "group_member_increase"
# 其余事件类型均按需导入使用
_ = (
    GroupDecreaseNotice,
    GroupBanNotice,
    GroupAdminNotice,
    GroupRecallNotice,
    FriendRecallNotice,
    FriendAddNotice,
    GroupUploadNotice,
    PokeNotice,
    FriendPokeNotice,
    GroupLuckyKingNotice,
    GroupHonorChangeNotice,
    GroupCardNotice,
    GroupEssenceNotice,
    GroupSignInNotice,
    MessageEditedEvent,
    RequestEvent,
)
```

---

## 4. 多模态图片解析（`resolve_image` / `resolve_images`）

各平台收到的 `ctx.images` 往往是不透明 `file_id`。使用 `resolve_images()` 可**并发**将其解析为大模型可直接读取的 `http(s)` URL 或 `data:` URI：

- **安全防护**：读取本地文件前强制校验常见图片魔数（PNG / JPEG / GIF / BMP / WebP），拒绝非图片文件；可通过 `allow_local_files=False` 彻底禁用本地文件读取；
- **防内存放大**：base64 解码前先预检长度上限（默认 `DEFAULT_MAX_BYTES = 4 MiB`）；
- **不阻塞事件循环**：本地文件 IO 与响应编码自动卸载到线程池，多图并发解析并保持原始顺序。

```python
from qingci_plugin_sdk import (
    DEFAULT_MAX_BYTES,
    MatcherContext,
    PluginBase,
    on_command,
    resolve_image,
    resolve_images,
)


class VisionPlugin(PluginBase):
    name = "vision"

    async def on_load(self) -> None:
        self.matchers = self.matchers or []

        @on_command("看图")
        async def describe(ctx: MatcherContext) -> str:
            urls = await resolve_images(
                self.connection,
                ctx.images,
                max_bytes=DEFAULT_MAX_BYTES,
                max_count=4,
            )
            if not urls:
                single = await resolve_image(self.connection, ctx.args, allow_local_files=False)
                urls = [single] if single else []
            if not urls:
                return "请附带图片后再试"
            return f"已解析 {len(urls)} 张图片"

        self.matchers.append(describe)

    async def on_unload(self) -> None:
        pass
```
