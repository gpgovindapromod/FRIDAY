"""Tool registration, JSON-Schema export, and safe execution runtime."""

from dataclasses import dataclass, field
import inspect
import json
from typing import Any, Callable

from backend.app.ai.base import ToolDefinition
from backend.app.services.memory import MemoryStore


@dataclass
class ToolContext:
    user_id: str
    memory: MemoryStore
    platform: str = "web"
    timezone: str | None = None
    coords: dict[str, float] | None = None
    capabilities: list[str] = field(default_factory=list)
    allow_local: bool = False


@dataclass
class ToolResult:
    output: str
    action: dict[str, Any] | None = None
    requires_confirmation: bool = False


@dataclass
class RegisteredTool:
    definition: ToolDefinition
    handler: Callable[..., Any]


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, RegisteredTool] = {}

    def register(
        self,
        name: str,
        description: str,
        parameters: dict[str, Any],
        handler: Callable[..., Any],
        requires_confirmation: bool = False,
    ) -> None:
        self._tools[name] = RegisteredTool(
            definition=ToolDefinition(
                name=name,
                description=description,
                parameters=parameters,
                requires_confirmation=requires_confirmation,
            ),
            handler=handler,
        )

    def definitions(self) -> list[ToolDefinition]:
        return [t.definition for t in self._tools.values()]

    async def execute(self, name: str, arguments: dict[str, Any], ctx: ToolContext) -> ToolResult:
        tool = self._tools.get(name)
        if not tool:
            return ToolResult(output=f"Unknown tool: {name}")

        try:
            sig = inspect.signature(tool.handler)
            kwargs = dict(arguments or {})
            if "ctx" in sig.parameters:
                kwargs["ctx"] = ctx

            res = tool.handler(**kwargs)
            if inspect.isawaitable(res):
                res = await res

            if isinstance(res, ToolResult):
                if tool.definition.requires_confirmation and res.action:
                    res.requires_confirmation = True
                    res.action["requires_confirmation"] = True
                return res

            if isinstance(res, dict) and "reply" in res:
                action = res.get("action")
                if tool.definition.requires_confirmation and action:
                    action["requires_confirmation"] = True
                return ToolResult(
                    output=str(res["reply"]),
                    action=action,
                    requires_confirmation=tool.definition.requires_confirmation,
                )

            if isinstance(res, (dict, list)):
                return ToolResult(output=json.dumps(res, ensure_ascii=False))

            return ToolResult(output=str(res))
        except Exception as exc:
            return ToolResult(output=f"Tool '{name}' failed: {exc}")
