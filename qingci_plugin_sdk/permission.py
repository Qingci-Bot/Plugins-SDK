# Copyright (C) 2026 Zhou Zhe (aka luoqingci)
# SPDX-License-Identifier: GPL-3.0-or-later

"""权限系统 — 插件 SDK 独立版本

支持权限组合（AND/OR/NOT），内置常用权限。
权限检查基于 event + ctx，返回 bool。
"""

import logging
from collections.abc import Callable

from .context import MessageContext

logger = logging.getLogger("qingci-bot.permission")


class Permission:
    """权限对象，支持 & | ~ 组合"""

    def __init__(self, checker: Callable | None = None, label: str = ""):
        self._checkers: list[Callable] = []
        self._label = label
        if checker is not None:
            self._checkers.append(checker)

    @property
    def label(self) -> str:
        """权限的可读标签（供命令管理/帮助等展示权限等级）"""
        return self._label

    async def check(self, bot, event: dict, ctx: MessageContext) -> bool:
        """检查权限：所有 checker 都通过才返回 True（AND 逻辑）

        任一 checker 抛异常即视为无权限（安全默认：不拒绝放行也不误放行），
        仅记 warning。
        """
        for checker in self._checkers:
            try:
                result = checker(bot, event, ctx)
                if hasattr(result, "__await__"):
                    result = await result
                if not result:
                    return False
            except Exception:
                logger.warning(f"权限 checker 异常: {checker!r}", exc_info=True)
                return False
        return True

    def __and__(self, other: "Permission") -> "Permission":
        perm = Permission()
        perm._checkers = self._checkers + other._checkers
        # 空 label（组合未命名的子权限）时显示可读的部件名，避免 `( & )`
        left = self._label or "?"
        right = other._label or "?"
        perm._label = f"({left} & {right})"
        return perm

    def __or__(self, other: "Permission") -> "Permission":
        left = self
        right = other

        async def combined_check(bot, event, ctx) -> bool:
            try:
                if await left.check(bot, event, ctx):
                    return True
            except Exception:
                return False
            try:
                return await right.check(bot, event, ctx)
            except Exception:
                return False

        left_label = self._label or "?"
        right_label = other._label or "?"
        return Permission(combined_check, label=f"({left_label} | {right_label})")

    def __invert__(self) -> "Permission":
        perm = Permission()
        original_checkers = self._checkers[:]

        async def _not_checker(bot, event, ctx):
            for c in original_checkers:
                r = c(bot, event, ctx)
                if hasattr(r, "__await__"):
                    r = await r
                if not r:
                    return True
            return False

        perm._checkers = [_not_checker]
        perm._label = f"~{self._label or '?'}"
        return perm


# ============ 内置权限 ============

EVERYONE = Permission(lambda bot, event, ctx: True, label="EVERYONE")
"""所有人"""


async def _is_superuser(bot, event, ctx):
    cfg = bot.config.bot if bot and bot.config else None
    if cfg is None:
        return False
    super_admin = getattr(cfg, "super_admin", None)
    if super_admin is None or ctx.user_id in ("", None):
        return False
    return str(ctx.user_id) == str(super_admin)


SUPERUSER = Permission(_is_superuser, label="SUPERUSER")
"""超级管理员（唯一，配置中的 super_admin）"""


async def _is_admin(bot, event, ctx):
    cfg = bot.config.bot if bot and bot.config else None
    if cfg is None:
        return False
    uid = ctx.user_id
    if uid in ("", None):
        return False
    uid_str = str(uid)
    # 预编译集合 O(1) 成员判断；超级管理员已包含在集合内（自动继承）
    admins = getattr(cfg, "admin_set", None)
    if admins is not None:
        return uid in admins or uid_str in admins
    # 兜底：旧配置对象无 admin_set 属性时回退到列表判断（统一转 str 避免 int/str 失配）
    super_admin = getattr(cfg, "super_admin", None)
    if super_admin is not None and uid_str == str(super_admin):
        return True
    return any(str(a) == uid_str for a in (cfg.admin_users or []))


ADMIN = Permission(_is_admin, label="ADMIN")
"""普通管理员（配置中的 admin_users，多个；超级管理员自动包含在内）"""


def _is_private(bot, event, ctx):
    return ctx.message_type == "private"


def _is_group(bot, event, ctx):
    return ctx.message_type == "group"


PRIVATE = Permission(_is_private, label="PRIVATE")
"""私聊消息"""

GROUP = Permission(_is_group, label="GROUP")
"""群聊消息"""

MEMBER = Permission(lambda bot, event, ctx: True, label="MEMBER")
"""普通群员（与 EVERYONE 等价但独立实例）"""


def _to_id_str(ids) -> list[str]:
    """把 int / str / 序列统一归一为字符串 ID 列表

    OneBot 12 事件里 user_id / group_id 均为字符串；传入数字（QQ 号等）
    会自动转为字符串，保证权限匹配不受平台 ID 类型差异影响。
    """
    if isinstance(ids, (int, str)):
        return [str(ids)]
    return [str(x) for x in ids]


def USER(user_ids: int | str | list[int | str]) -> Permission:
    """指定用户可用"""
    ids = _to_id_str(user_ids)
    id_set = frozenset(ids)
    return Permission(
        lambda bot, event, ctx: str(ctx.user_id) in id_set,
        label=f"USER({', '.join(ids)})",
    )


def GROUP_MEMBER(group_ids: int | str | list[int | str]) -> Permission:
    """指定群的成员可用（仅群聊消息生效）

    参数为群号列表；私聊消息一律不匹配。
    """
    ids = _to_id_str(group_ids)
    id_set = frozenset(ids)
    return Permission(
        lambda bot, event, ctx: ctx.message_type == "group" and str(ctx.group_id) in id_set,
        label=f"GROUP_MEMBER({', '.join(ids)})",
    )


def describe_permission(perm: Permission) -> str:
    """返回权限的可读标签；未标注的自定义权限返回 CUSTOM"""
    return perm.label if perm and perm.label else "CUSTOM"
