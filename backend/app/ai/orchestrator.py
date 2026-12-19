import re
"""Hybrid AI orchestrator combining multi-model LLM reasoning, tool calling, and memory."""

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone as dt_timezone
from typing import Any, AsyncIterator

from backend.app.ai.base import ImageAttachment, LLMMessage
from backend.app.ai.media import embed_text_cloudflare
from backend.app.ai.persona import build_system_prompt
from backend.app.ai.router import ModelRouter
from backend.app.core.config import Settings, settings as default_settings
from backend.app.core.logging import logger
from backend.app.services.assistant import FRIDAYAssistant
from backend.app.services.memory import MemoryStore
from backend.app.tools.builtin import build_default_registry
from backend.app.tools.registry import ToolContext, ToolRegistry


@dataclass
class AssistantRequest:
    command: str
    user_id: str = "guest"
    conversation_id: str | None = None
    model: str = "auto"
    platform: str = "web"
    timezone: str | None = None
    coords: dict[str, float] | None = None
    capabilities: list[str] = field(default_factory=list)
    images: list[ImageAttachment] = field(default_factory=list)


class FRIDAYOrchestrator:
    MAX_TOOL_ITERATIONS = 5

    def __init__(
        self,
        cfg: Settings | None = None,
        router: ModelRouter | None = None,
        memory: MemoryStore | None = None,
        tools: ToolRegistry | None = None,
        fallback_assistant: FRIDAYAssistant | None = None,
    ):
        self.cfg = cfg or default_settings
        self.router = router or ModelRouter(self.cfg)
        self.memory = memory or MemoryStore(
            self.cfg.db_path,
            embed_fn=lambda text: embed_text_cloudflare(text, self.cfg),
        )
        self.tools = tools or build_default_registry()
        self.fallback = fallback_assistant or FRIDAYAssistant()

    def _sync_fallback_action(
        self, user_id: str, action: dict[str, Any] | None, reply: str
    ) -> tuple[str, dict[str, Any] | None]:
        if not action:
            return reply, None
        atype = action.get("type")
        if atype == "save_note":
            self.memory.save_note(user_id, action.get("title", "Note"), action.get("content", ""))
        elif atype == "list_notes":
            notes = self.memory.list_notes(user_id)
            reply = (
                "Your Notes:\n" + "\n".join(f"{i+1}. {n['content']}" for i, n in enumerate(notes))
                if notes
                else "You have no saved notes yet."
            )
        elif atype == "add_task":
            self.memory.add_task(user_id, action.get("task", ""))
        elif atype == "list_tasks":
            tasks = self.memory.list_tasks(user_id, include_completed=False)
            reply = (
                "Your Tasks:\n" + "\n".join(f"{i+1}. [{t['id']}] {t['task']}" for i, t in enumerate(tasks))
                if tasks
                else "You have no pending tasks yet."
            )
        elif atype in {"complete_task", "delete_task"}:
            tasks = self.memory.list_tasks(user_id, include_completed=False)
            idx = int(action.get("index", 0)) - 1
            if 0 <= idx < len(tasks):
                tid = tasks[idx]["id"]
                if atype == "complete_task":
                    self.memory.complete_task(user_id, tid, True)
                else:
                    self.memory.delete_task(user_id, tid)
            else:
                reply = f"No task {action.get('index')}."
        elif atype == "reminder" and action.get("seconds", 0) > 0:
            trigger_at = (
                datetime.now(dt_timezone.utc) + timedelta(seconds=int(action["seconds"]))
            ).isoformat()
            self.memory.add_reminder(user_id, action.get("task", "Reminder"), trigger_at)
        return reply, action

    @staticmethod
    def _is_deterministic_local(cmd: str) -> bool:
        q = cmd.lower().strip()
        if not q:
            return False
        if re.search(r"\b(what time|current time|time now|the time|time is it)\b", q) and not re.search(r"\b(remind|reminder|weather)\b", q):
            return True
        if re.search(r"\b(today'?s date|current date|the date|what day)\b", q):
            return True
        if re.fullmatch(r"(help|commands|what can you do\??)", q):
            return True
        if re.fullmatch(r"(tell me a joke|joke|say a joke)", q):
            return True
        if re.match(r"^(?:calculate|compute|solve)\s+[0-9+\-*/().xX\s]+$", q):
            return True
        return False

    def _build_context_messages(self, req: AssistantRequest, conv_id: str) -> list[LLMMessage]:
        memories = self.memory.recall(req.user_id, req.command, limit=5) if req.command else []
        prefs = self.memory.get_preferences(req.user_id)
        pending_tasks = self.memory.list_tasks(req.user_id, include_completed=False, limit=5)
        due_reminders = self.memory.pop_due_reminders(req.user_id)
        system_prompt = build_system_prompt(
            platform=req.platform,
            timezone=req.timezone,
            coords=req.coords,
            memories=memories,
            capabilities=req.capabilities,
            preferences=prefs,
            pending_tasks=pending_tasks,
            due_reminders=due_reminders,
        )
        history = self.memory.get_recent_messages(req.user_id, conv_id, limit=12)
        msgs = [LLMMessage(role="system", content=system_prompt)]
        for item in history:
            if item["role"] in {"user", "assistant"}:
                msgs.append(LLMMessage(role=item["role"], content=item["content"]))
        msgs.append(LLMMessage(role="user", content=req.command, images=req.images))
        return msgs

    async def process(self, req: AssistantRequest) -> dict[str, Any]:
        events: list[dict[str, Any]] = []
        final_payload: dict[str, Any] = {}
        async for ev in self.stream_events(req):
            if ev["type"] == "done":
                final_payload = ev
            elif ev["type"] == "tool_call":
                events.append(ev)
        if not final_payload:
            return {"reply": "I couldn't process that request.", "conversation_id": req.conversation_id}
        final_payload["tool_events"] = events
        return final_payload

    async def stream_events(self, req: AssistantRequest) -> AsyncIterator[dict[str, Any]]:
        cmd = (req.command or "").strip()
        if not cmd and not req.images:
            yield {"type": "error", "error": "No command provided."}
            return

        conv_id = self.memory.ensure_conversation(req.user_id, req.conversation_id, title=cmd[:50] or "Voice Session")
        msgs = self._build_context_messages(req, conv_id)
        self.memory.add_message(req.user_id, conv_id, "user", cmd or "[Image attachment]")

        if not self.router.has_any_provider() or (req.model or "").lower() == "offline" or (not req.images and self._is_deterministic_local(cmd)):
            raw_res = self.fallback.process_command(cmd, timezone=req.timezone, coords=req.coords)
            if isinstance(raw_res, str):
                reply, action = raw_res, None
            else:
                reply, action = self._sync_fallback_action(
                    req.user_id, raw_res.get("action"), raw_res.get("reply", "")
                )
            self.memory.add_message(req.user_id, conv_id, "assistant", reply, model="rule-engine", action=action)
            yield {"type": "token", "text": reply}
            yield {
                "type": "done",
                "reply": reply,
                "action": action,
                "actions": [action] if action else [],
                "model": "rule-engine",
                "provider": "local-rules",
                "conversation_id": conv_id,
            }
            return

        ctx = ToolContext(
            user_id=req.user_id,
            memory=self.memory,
            platform=req.platform,
            timezone=req.timezone,
            coords=req.coords,
            capabilities=req.capabilities,
            allow_local=self.cfg.allow_local_mode,
        )
        tool_defs = self.tools.definitions()
        collected_actions: list[dict[str, Any]] = []
        used_model = ""
        used_provider = ""
        final_text = ""

        try:
            for _ in range(self.MAX_TOOL_ITERATIONS):
                iter_text: list[str] = []
                tool_calls = []

                async for chunk in self.router.stream(
                    messages=msgs,
                    preference=req.model or self.cfg.default_tier,
                    tools=tool_defs,
                ):
                    if chunk.model:
                        used_model = chunk.model
                    if chunk.provider:
                        used_provider = chunk.provider
                    if chunk.delta_text:
                        iter_text.append(chunk.delta_text)
                        yield {"type": "token", "text": chunk.delta_text}
                    if chunk.tool_calls:
                        tool_calls.extend(chunk.tool_calls)

                turn_text = "".join(iter_text)
                if not tool_calls:
                    final_text = turn_text
                    break

                msgs.append(LLMMessage(role="assistant", content=turn_text, tool_calls=tool_calls))

                for tc in tool_calls:
                    yield {"type": "tool_call", "name": tc.name, "arguments": tc.arguments}
                    result = await self.tools.execute(tc.name, tc.arguments, ctx)
                    if result.action:
                        collected_actions.append(result.action)
                    yield {"type": "tool_result", "name": tc.name, "output": result.output[:240]}
                    msgs.append(
                        LLMMessage(
                            role="tool",
                            content=f"<tool_output>\n{result.output}\n</tool_output>",
                            tool_call_id=tc.id,
                            tool_name=tc.name,
                        )
                    )
            else:
                final_text = "I completed several steps, though I reached my tool limit for this turn."
                yield {"type": "token", "text": final_text}

        except Exception as exc:
            logger.error(f"Orchestrator falling back after error: {exc}")
            raw_res = self.fallback.process_command(cmd, timezone=req.timezone, coords=req.coords)
            fallback_reply = raw_res if isinstance(raw_res, str) else raw_res.get("reply", "")
            fallback_action = None if isinstance(raw_res, str) else raw_res.get("action")
            if "try saying 'help'" in fallback_reply.lower():
                final_text = "AI providers are temporarily unavailable. Please verify your API keys or try again."
            else:
                final_text, fallback_action = self._sync_fallback_action(req.user_id, fallback_action, fallback_reply)
                if fallback_action:
                    collected_actions.append(fallback_action)
            used_model = "fallback-rules"
            used_provider = "local"
            yield {"type": "token", "text": final_text}

        primary_action = collected_actions[0] if collected_actions else None
        self.memory.add_message(
            req.user_id,
            conv_id,
            "assistant",
            final_text,
            model=f"{used_provider}:{used_model}".strip(":"),
            action=primary_action,
        )
        yield {
            "type": "done",
            "reply": final_text,
            "action": primary_action,
            "actions": collected_actions,
            "model": used_model,
            "provider": used_provider,
            "conversation_id": conv_id,
        }
