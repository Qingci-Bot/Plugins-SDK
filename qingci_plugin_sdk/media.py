# Copyright (C) 2026 Zhou Zhe (aka luoqingci)
# SPDX-License-Identifier: GPL-3.0-or-later

"""媒体资源解析 — 把平台图片引用换成模型可读取的地址

各平台下发的图片引用通常是不透明 ID（OneBot 12 的 `file_id`、Telegram 的
`file_id`），大模型无法读取。本模块负责把它换成 `http(s)` URL 或 `data:` URI。

**零运行时依赖**：只用标准库，不引入 httpx 之类的 HTTP 客户端。因此这里只做
「解析」不做「下载」——远端 URL 直接返回，由模型侧拉取；只有平台 API 明确
返回 base64、或给出本地文件路径时，才在本地编码成 data URI。

典型用法（插件在调用 LLM 前）：

    from qingci_plugin_sdk import resolve_images

    images = await resolve_images(self.connection, ctx.images)
    reply = await self.llm.chat(message=ctx.plain_text, images=images or None)
"""

from __future__ import annotations

import asyncio
import base64
import logging
from pathlib import Path
from typing import Any

__all__ = ["resolve_image", "resolve_images", "DEFAULT_MAX_BYTES"]

logger = logging.getLogger("qingci-bot.sdk.media")

# 单图默认上限 4 MiB：主流视觉模型单图限制多在 5–20 MB，
# 且 base64 编码会再膨胀约 4/3，留出余量。
DEFAULT_MAX_BYTES = 4 * 1024 * 1024

# 已可直接使用的前缀（无需解析）
_PASSTHROUGH_PREFIXES = ("http://", "https://", "data:")

_BASE64_PREFIX = "base64://"

# 魔数 → MIME（data URI 需要正确的类型，否则部分服务端会拒绝）
_MAGIC: tuple[tuple[bytes, str], ...] = (
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"GIF87a", "image/gif"),
    (b"GIF89a", "image/gif"),
    (b"BM", "image/bmp"),
)


def _detect_image_mime(data: bytes) -> str | None:
    """按魔数检测常见图片 MIME；非图片字节返回 None"""
    for magic, mime in _MAGIC:
        if data.startswith(magic):
            return mime
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def _sniff_mime(data: bytes) -> str:
    """按魔数猜 MIME，猜不出按 PNG 处理（模型侧多数会自行纠正）"""
    return _detect_image_mime(data) or "image/png"


def _to_data_uri(data: bytes, mime: str | None = None) -> str:
    return f"data:{mime or _sniff_mime(data)};base64,{base64.b64encode(data).decode('ascii')}"


def _from_local_file(path: Path, max_bytes: int) -> str | None:
    """本地文件 → data URI（先看大小，再验图片魔数，防止误读非图片本地文件）"""
    try:
        size = path.stat().st_size
    except OSError:
        return None
    if size <= 0:
        return None
    if size > max_bytes:
        logger.warning("图片过大已跳过：%s（%d 字节 > 上限 %d）", path, size, max_bytes)
        return None
    try:
        data = path.read_bytes()
    except OSError as e:
        logger.warning("读取本地图片失败：%s（%s）", path, e)
        return None
    mime = _detect_image_mime(data)
    if mime is None:
        logger.warning("本地文件非有效图片格式，已跳过：%s", path)
        return None
    return _to_data_uri(data, mime)


def _decode_base64_image(b64: str, max_bytes: int) -> str | None:
    """解码 base64 图片并在解码前拦截明显超长负载，避免内存峰值"""
    raw = b64[len(_BASE64_PREFIX) :] if b64.startswith(_BASE64_PREFIX) else b64
    if not raw:
        return None
    # base64 编码长度约为原字节的 4/3；先粗检上限，避免超大载荷先分配内存
    max_b64_len = (max_bytes * 4 // 3) + 16
    if len(raw) > max_b64_len:
        logger.warning("图片 base64 过大已跳过：%d 字符 > 上限估算 %d", len(raw), max_b64_len)
        return None
    try:
        data = base64.b64decode(raw, validate=False)
    except (ValueError, TypeError):
        return None
    if not data:
        return None
    if len(data) > max_bytes:
        logger.warning("图片过大已跳过：%d 字节 > 上限 %d", len(data), max_bytes)
        return None
    return _to_data_uri(data)


def _from_response(
    resp: dict[str, Any],
    max_bytes: int,
    *,
    allow_local_files: bool = True,
) -> str | None:
    """从平台 API 响应里提取可用地址

    兼容三种返回形态（不同实现端不一致）：
    - `url`：CDN 直链，直接可用
    - `base64`：内联数据
    - `file`：可能是本地路径、`base64://` 串或文件名
    """
    url = resp.get("url")
    if isinstance(url, str) and url.startswith(_PASSTHROUGH_PREFIXES):
        return url

    b64 = resp.get("base64")
    if isinstance(b64, str) and b64:
        return _decode_base64_image(b64, max_bytes)

    file = resp.get("file")
    if isinstance(file, str) and file:
        if file.startswith(_PASSTHROUGH_PREFIXES):
            return file
        if file.startswith(_BASE64_PREFIX):
            return _decode_base64_image(file, max_bytes)
        if allow_local_files:
            try:
                path = Path(file)
                if path.is_file():
                    return _from_local_file(path, max_bytes)
            except OSError:
                pass

    return None


async def resolve_image(
    connection: Any,
    ref: str,
    *,
    max_bytes: int = DEFAULT_MAX_BYTES,
    timeout: float = 15.0,
    allow_local_files: bool = True,
) -> str | None:
    """把一个图片引用解析为模型可读取的地址

    Args:
        connection: 宿主注入的 `self.connection`（提供 `call_api`）
        ref: 图片引用——可能是 URL、data URI、`base64://` 串、本地路径或不透明 file_id
        max_bytes: 本地编码时的字节上限（URL 直链不受此限制）
        timeout: 调用平台 API 的超时（秒）
        allow_local_files: 是否允许读取本地图片文件（默认 True，且强制校验图片魔数）

    Returns:
        `http(s)` URL 或 `data:` URI；无法解析时返回 None（调用方应跳过该图）
    """
    ref = (ref or "").strip()
    if not ref:
        return None
    if ref.startswith(_PASSTHROUGH_PREFIXES):
        return ref

    # base64:// 必须先于本地路径判断：内联图片可能长达数 MB，
    # 当成路径去 stat 会在 Linux 上抛 OSError（File name too long）
    if ref.startswith(_BASE64_PREFIX):
        return _decode_base64_image(ref, max_bytes)

    # 本地路径（部分适配器直接下发文件路径）。
    # is_file() 对超长/非法路径会抛 OSError，需兜住；文件读取放线程池避免阻塞事件循环。
    if allow_local_files:
        try:
            path = Path(ref)
            if path.is_file():
                return await asyncio.to_thread(_from_local_file, path, max_bytes)
        except OSError:
            pass

    if connection is None:
        return None

    # 平台 API：v11 用 get_image(file=...)，v12 用 get_file(file_id=...)
    for action, params in (
        ("get_image", {"file": ref}),
        ("get_file", {"file_id": ref}),
    ):
        try:
            resp = await connection.call_api(action, params, timeout=timeout)
        except Exception as e:  # noqa: BLE001 - 适配器实现差异大，统一降级
            logger.debug("调用 %s 失败（%s）：%s", action, ref, e)
            continue
        if not isinstance(resp, dict):
            continue
        resolved = await asyncio.to_thread(
            _from_response, resp, max_bytes, allow_local_files=allow_local_files
        )
        if resolved:
            return resolved

    logger.warning("无法解析图片引用，已跳过：%s", ref)
    return None


async def resolve_images(
    connection: Any,
    refs: list[str] | None,
    *,
    max_bytes: int = DEFAULT_MAX_BYTES,
    max_count: int = 4,
    timeout: float = 15.0,
    allow_local_files: bool = True,
) -> list[str]:
    """并发批量解析图片引用，跳过无法解析的项（保持原始顺序）

    Args:
        refs: 原始引用列表（通常是 `ctx.images`）
        max_count: 最多保留几张（视觉模型对图片数量通常有限制，也控制成本）
        allow_local_files: 是否允许读取本地图片文件（默认 True，且强制校验图片魔数）
    """
    if not refs:
        return []
    targets = list(refs)[:max_count] if max_count > 0 else list(refs)
    results = await asyncio.gather(
        *(
            resolve_image(
                connection,
                ref,
                max_bytes=max_bytes,
                timeout=timeout,
                allow_local_files=allow_local_files,
            )
            for ref in targets
        )
    )
    return [item for item in results if item]
