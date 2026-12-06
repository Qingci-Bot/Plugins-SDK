# Copyright (C) 2026 Zhou Zhe (aka luoqingci)
# SPDX-License-Identifier: GPL-3.0-or-later

"""插件级 LLM 工具声明（Function Calling）— 插件 SDK 独立版本

允许插件用装饰器直接注册 Function Calling 工具，构建「LLM 原生插件」生态。
工具在插件加载时注册到主项目全局 ToolRegistry，卸载时自动注销。

用法（模块级装饰器）：
    from qingci_plugin_sdk import llm_tool

    @llm_tool(description="查询城市天气")
    def get_weather(city: str = "北京") -> str:
        return f"{city}: 晴 25°C"

也可以显式声明标准 JSON Schema 参数：
    @llm_tool(
        name="sum",
        description="计算两个整数之和",
        parameters={
            "type": "object",
            "properties": {
                "a": {"type": "integer", "description": "加数"},
                "b": {"type": "integer", "description": "加数"},
            },
            "required": ["a", "b"],
        },
    )
    def add(a: int, b: int) -> int:
        return a + b

工具注册名由主项目自动加插件名前缀（<plugin_name>_<tool_name>），避免跨插件冲突。
本 SDK 提供声明与收集机制；实际注册由主项目 PluginManager 完成。

⚠️ **仅用于模块级自由函数**：装饰器收集到的是原函数对象（未绑定），宿主按
`handler(**args)` 零参调用。若装饰插件方法（首个参数为 self/cls），收集到的是
未绑定方法，运行时缺 self 抛 TypeError。装饰器已对类内定义（__qualname__ 含点）
的函数拒绝收集并告警；插件方法请用 `tool_registry.register(handler=self.method)`。
"""

import contextvars
import inspect
import logging
import types
from dataclasses import dataclass, field
from typing import Any, Union, get_args, get_origin, get_type_hints

logger = logging.getLogger("qingci-bot.sdk.llm_tool")


@dataclass
class LlmToolSpec:
    """LLM 工具声明（插件加载时收集，注册到全局注册表）"""

    name: str
    handler: Any
    description: str = ""
    parameters: dict = field(default_factory=lambda: {"type": "object", "properties": {}})


def _annotation_to_json_schema(ann: Any) -> dict[str, Any]:
    """将常见 Python 类型注解转为标准 JSON Schema（零第三方依赖）"""
    if ann is inspect.Parameter.empty or ann is Any:
        return {"type": "string"}
    if ann is bool:
        return {"type": "boolean"}
    if ann is int:
        return {"type": "integer"}
    if ann is float:
        return {"type": "number"}
    if ann is str:
        return {"type": "string"}
    if ann in (list, tuple, set):
        return {"type": "array"}
    if ann is dict:
        return {"type": "object"}

    origin = get_origin(ann)
    args = get_args(ann)

    # Optional[T] / T | None：解包出非 None 分支
    if origin in (Union, types.UnionType):
        non_none = [a for a in args if a is not type(None)]
        if len(non_none) == 1:
            return _annotation_to_json_schema(non_none[0])
        return {"type": "string"}

    if origin in (list, tuple, set):
        schema: dict[str, Any] = {"type": "array"}
        if args and args[0] is not Ellipsis:
            schema["items"] = _annotation_to_json_schema(args[0])
        return schema

    if origin is dict:
        return {"type": "object"}

    return {"type": "string"}


def _infer_parameters_schema(func: Any) -> dict[str, Any]:
    """从函数签名与类型注解自动推断 JSON Schema（缺省 parameters 时使用）"""
    try:
        sig = inspect.signature(func)
    except (TypeError, ValueError):
        return {"type": "object", "properties": {}}

    try:
        hints = get_type_hints(func)
    except Exception:
        hints = {}

    properties: dict[str, Any] = {}
    required: list[str] = []
    for pname, param in sig.parameters.items():
        if param.kind in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD):
            continue
        ann = hints.get(pname, param.annotation)
        prop = _annotation_to_json_schema(ann)
        if param.default is not inspect.Parameter.empty:
            if isinstance(param.default, (str, int, float, bool)) or param.default is None:
                prop["default"] = param.default
        else:
            required.append(pname)
        properties[pname] = prop

    schema: dict[str, Any] = {"type": "object", "properties": properties}
    if required:
        schema["required"] = required
    return schema


# 模块级工具收集栈：使用 ContextVar 存不可变栈元组，同时隔离多线程与并发 asyncio 协程，
# 并支持嵌套加载（内层 end 不会丢弃外层已收集的工具）。
_collector_stack: contextvars.ContextVar[tuple[list[LlmToolSpec], ...]] = contextvars.ContextVar(
    "qingci_llm_tool_collector_stack",
    default=(),
)


def llm_tool(
    name: str | None = None,
    description: str = "",
    parameters: dict | None = None,
):
    """声明插件级 LLM 工具（装饰器工厂）

    Args:
        name: 工具名（默认取函数名）
        description: 工具描述（供模型判断何时调用，默认取函数 docstring）
        parameters: 标准 JSON Schema 参数定义（缺省时自动从函数签名与类型注解推断）
    """

    def decorator(func):
        qualname = getattr(func, "__qualname__", "")
        # 模块层类内定义的方法（qualname 形如 "Class.method"）宿主按零参调用会缺
        # self，拒绝收集避免运行时 TypeError；嵌套/局部函数（含 "<locals>"）放行。
        if "." in qualname and "<locals>" not in qualname:
            logger.warning(
                "@llm_tool 仅用于模块级自由函数，已忽略类方法 %s；"
                "插件方法请用 tool_registry.register(handler=self.method)",
                qualname,
            )
            return func
        spec = LlmToolSpec(
            name=name or func.__name__,
            handler=func,
            description=description or (func.__doc__ or "").strip(),
            parameters=parameters if parameters is not None else _infer_parameters_schema(func),
        )
        stack = _collector_stack.get()
        if stack:
            stack[-1].append(spec)
        return func

    return decorator


def begin_tool_collection() -> list[LlmToolSpec]:
    """开始收集模块级 LLM 工具，返回本次收集列表（可嵌套）"""
    collector: list[LlmToolSpec] = []
    _collector_stack.set((*_collector_stack.get(), collector))
    return collector


def end_tool_collection():
    """结束最近一次收集（仅弹出栈顶，不影响外层收集器）"""
    stack = _collector_stack.get()
    if stack:
        _collector_stack.set(stack[:-1])
