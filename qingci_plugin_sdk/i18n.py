# Copyright (C) 2026 Zhou Zhe (aka luoqingci)
# SPDX-License-Identifier: GPL-3.0-or-later

"""轻量国际化（i18n）— 插件 SDK 独立版本

提供零依赖的翻译查找与格式化，供插件声明多语言资源（与主项目
bot.i18n.I18n 行为一致）。

使用方式：
    from qingci_plugin_sdk import I18n

    i18n = I18n("zh-CN")
    i18n.load_dir("/path/to/plugin/i18n")   # 加载 i18n/<locale>.json
    i18n.t("hello", name="世界")            # -> "你好，世界"

翻译文件约定：插件目录下 i18n/<locale>.json，形如
    { "hello": "你好，{name}" }
未命中的 key 原样返回 key 本身，避免崩溃。
"""

import json
import logging
from pathlib import Path

logger = logging.getLogger("qingci-bot.i18n")


class I18n:
    """轻量翻译器（支持多语言分桶缓存与 fallback_locale 回退）"""

    def __init__(
        self,
        locale: str = "zh-CN",
        translations: dict | None = None,
        *,
        fallback_locale: str = "zh-CN",
    ):
        self._locale = locale
        self._fallback_locale = fallback_locale
        self._locales: dict[str, dict[str, str]] = {locale: dict(translations or {})}

    @property
    def _data(self) -> dict[str, str]:
        """当前 locale 的翻译字典（向后兼容旧代码直接访问 _data）"""
        return self._locales.setdefault(self._locale, {})

    @property
    def locale(self) -> str:
        return self._locale

    @locale.setter
    def locale(self, value: str) -> None:
        self._locale = value
        self._locales.setdefault(value, {})

    @property
    def fallback_locale(self) -> str:
        return self._fallback_locale

    @fallback_locale.setter
    def fallback_locale(self, value: str) -> None:
        self._fallback_locale = value

    def t(self, key: str, **kwargs) -> str:
        """翻译 key，支持 {placeholder} 格式化。

        查找顺序：当前 locale → fallback_locale → 原样返回 key（便于发现缺失资源而不崩溃）。
        """
        current = self._locales.get(self._locale)
        if current is not None and key in current:
            template = current[key]
        else:
            fallback = self._locales.get(self._fallback_locale)
            if fallback is not None and key in fallback:
                template = fallback[key]
            else:
                template = key
        if kwargs and isinstance(template, str) and "{" in template:
            try:
                return template.format(**kwargs)
            except (KeyError, IndexError, ValueError):
                return template
        return template

    # 便捷别名：插件内可 self._ = self.i18n.t
    def __call__(self, key: str, **kwargs) -> str:
        return self.t(key, **kwargs)

    def load_dir(self, directory, locale: str | None = None) -> bool:
        """从目录加载 i18n/<locale>.json（locale 为空用当前 locale）。

        Returns:
            True 表示成功加载了翻译文件
        """
        target = locale or self.locale
        path = Path(directory) / "i18n" / f"{target}.json"
        if not path.is_file():
            return False
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                self._locales.setdefault(target, {}).update(data)
                return True
        except (json.JSONDecodeError, OSError) as e:
            logger.warning(f"i18n 翻译文件加载失败 {path}: {e}")
        return False

    def set(self, key: str, value: str, *, locale: str | None = None) -> None:
        """手动设置单条翻译（默认写入当前 locale）"""
        target = locale or self._locale
        self._locales.setdefault(target, {})[key] = value
