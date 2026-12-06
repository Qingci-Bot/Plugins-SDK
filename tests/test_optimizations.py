# Copyright (C) 2026 Zhou Zhe (aka luoqingci)
# SPDX-License-Identifier: GPL-3.0-or-later

"""v1.16.0 优化项回归测试

覆盖：
- media: 本地非图片文件拦截、allow_local_files 开关、并发解析保序
- segments: v11 图片段嗅探、CQ 码反转义
- events: 未知请求类型回退 RequestEvent、非数字 OpenID 保留为 str
- permission: SUPERUSER/ADMIN 跨 int/str ID 匹配、空 label 组合一致性
- rule: ~Rule 不泄漏内部 checker 对 ctx 的副作用
- ratelimit: 被拒绝的新键不驱逐已有活跃用户
- i18n: 多 locale 分桶缓存与 fallback_locale 回退
- matcher/llm_tool: ContextVar 协程隔离
"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

from qingci_plugin_sdk import (
    ADMIN,
    SUPERUSER,
    I18n,
    MatcherContext,
    Message,
    MessageContext,
    Permission,
    RateLimiter,
    RequestEvent,
    begin_module_collection,
    begin_tool_collection,
    command,
    end_module_collection,
    end_tool_collection,
    llm_tool,
    on_command,
    parse_cq_string,
    parse_notice_event,
    parse_request_event,
    resolve_image,
    resolve_images,
    subcommand,
)

PNG_HEAD = b"\x89PNG\r\n\x1a\n"


async def test_media_rejects_non_image_local_file(tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("API_KEY=super-secret", encoding="utf-8")
    assert await resolve_image(None, str(secret)) is None


async def test_media_allow_local_files_false(tmp_path):
    img = tmp_path / "pic.png"
    img.write_bytes(PNG_HEAD + b"1234")
    assert await resolve_image(None, str(img), allow_local_files=False) is None
    out = await resolve_image(None, str(img), allow_local_files=True)
    assert out is not None and out.startswith("data:image/png;base64,")


async def test_media_resolve_images_concurrent_preserves_order():
    class _DelayedConn:
        def __init__(self):
            self.active = 0
            self.max_active = 0

        async def call_api(self, action, params, timeout=15.0):
            self.active += 1
            self.max_active = max(self.max_active, self.active)
            await asyncio.sleep(0.02)
            self.active -= 1
            return {"url": f"https://cdn.example.com/{params['file']}.png"}

    conn = _DelayedConn()
    urls = await resolve_images(conn, ["a", "b", "c"])
    assert urls == [
        "https://cdn.example.com/a.png",
        "https://cdn.example.com/b.png",
        "https://cdn.example.com/c.png",
    ]
    assert conn.max_active >= 2


def test_segments_v11_image_sniffing_and_cq_unescape():
    # 纯 v11 image 段（无 at/record/reply）也能正确归一为 file_id
    msg = Message.from_raw([{"type": "image", "data": {"file": "abc.jpg"}}])
    assert msg.as_dicts() == [{"type": "image", "data": {"file_id": "abc.jpg"}}]

    # CQ 码实体反转义（含 &amp; / &#91; / &#93; / &#44;）
    segs = parse_cq_string("a&#91;1&#93; &amp; [CQ:image,file=a&#44;b&amp;c.png]")
    assert segs == [
        {"type": "text", "data": {"text": "a[1] & "}},
        {"type": "image", "data": {"file_id": "a,b&c.png"}},
    ]


def test_events_unknown_request_and_openid_preserved():
    unknown_req = parse_request_event(
        {"type": "request", "detail_type": "guild", "user_id": "OPENID_XYZ"}
    )
    assert type(unknown_req) is RequestEvent
    assert unknown_req.user_id == "OPENID_XYZ"

    notice = parse_notice_event(
        {
            "type": "notice",
            "detail_type": "group_member_increase",
            "group_id": "GROUP_OPENID_1",
            "user_id": "USER_OPENID_2",
            "operator_id": "OP_OPENID_3",
        }
    )
    assert notice.group_id == "GROUP_OPENID_1"
    assert notice.user_id == "USER_OPENID_2"
    assert notice.operator_id == "OP_OPENID_3"


async def test_permission_str_int_normalization_and_empty_labels():
    bot = SimpleNamespace(
        config=SimpleNamespace(bot=SimpleNamespace(super_admin=10001, admin_users=[20002]))
    )
    ctx_su = MessageContext(user_id="10001")
    ctx_admin = MessageContext(user_id="20002")
    assert await SUPERUSER.check(bot, {}, ctx_su) is True
    assert await ADMIN.check(bot, {}, ctx_su) is True
    assert await ADMIN.check(bot, {}, ctx_admin) is True

    anon1 = Permission(lambda b, e, c: False)
    anon2 = Permission(lambda b, e, c: True)
    assert (anon1 | anon2).label == "(? | ?)"
    assert (~anon1).label == "~?"


async def test_rule_invert_restores_ctx():
    ctx = MatcherContext(plain_text="/admin ban user1")
    rule = command("admin") & ~subcommand("admin", "ban")
    matched = await rule.check(None, {}, ctx)
    assert matched is False
    # ~subcommand 失败后，ctx.command / ctx.subcommand / ctx.args 应保持 command("admin") 阶段的值
    assert ctx.command == "admin"
    assert ctx.subcommand == ""
    assert ctx.args == "ban user1"


def test_ratelimit_rejected_new_key_does_not_evict():
    limiter = RateLimiter(daily_limit=0, cooldown_seconds=0, max_entries=1)
    # 预先写入一条已有记录（通过临时调高上限）
    limiter.daily_limit = 5
    assert limiter.check("u1")[0] is True
    limiter.daily_limit = 0
    # 新用户被拒绝时不应驱逐 u1
    assert limiter.check("u2")[0] is False
    assert "u1" in limiter._data
    assert "u2" not in limiter._data


def test_i18n_multi_locale_and_fallback(tmp_path):
    i18n_dir = tmp_path / "i18n"
    i18n_dir.mkdir()
    (i18n_dir / "zh-CN.json").write_text(
        '{"hello": "你好，{name}", "only_zh": "仅中文"}', encoding="utf-8"
    )
    (i18n_dir / "en-US.json").write_text('{"hello": "Hello, {name}"}', encoding="utf-8")

    tr = I18n("zh-CN")
    assert tr.load_dir(tmp_path, "zh-CN") is True
    assert tr.load_dir(tmp_path, "en-US") is True

    assert tr.t("hello", name="鱼") == "你好，鱼"
    tr.locale = "en-US"
    assert tr.t("hello", name="Fish") == "Hello, Fish"
    # en-US 缺失时回退到 fallback_locale (zh-CN)
    assert tr.t("only_zh") == "仅中文"
    # 切回 zh-CN 无需重读磁盘
    tr.locale = "zh-CN"
    assert tr.t("hello", name="世界") == "你好，世界"


async def test_collectors_isolated_across_asyncio_tasks():
    async def load_task(name: str):
        m_col = begin_module_collection()
        t_col = begin_tool_collection()
        try:
            await asyncio.sleep(0.01)

            @on_command(name)
            async def _cmd(ctx):
                return name

            @llm_tool(name=f"tool_{name}")
            def _tool(x: str) -> str:
                return x

            return [m.meta["command"] for m in m_col], [t.name for t in t_col]
        finally:
            end_tool_collection()
            end_module_collection()

    (m1, t1), (m2, t2) = await asyncio.gather(load_task("alpha"), load_task("beta"))
    assert m1 == ["alpha"] and t1 == ["tool_alpha"]
    assert m2 == ["beta"] and t2 == ["tool_beta"]
