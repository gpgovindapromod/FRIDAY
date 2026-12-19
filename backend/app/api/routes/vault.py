"""Notes, tasks, contacts, reminders, memories, conversations, and preferences endpoints."""

from typing import Any
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from backend.app.ai.character import PERSONA_MODES
from backend.app.ai.media import FRIDAY_VOICES
from backend.app.api.deps import get_current_user_id, orchestrator

router = APIRouter()


class NotePayload(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    content: str = Field(min_length=1, max_length=5000)


class TaskPayload(BaseModel):
    task: str = Field(min_length=1, max_length=500)
    priority: int = Field(default=1, ge=1, le=3)
    due_date: str = Field(default="", max_length=40)


class TaskUpdatePayload(BaseModel):
    completed: bool


class ContactPayload(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(default="", max_length=30)
    email: str = Field(default="", max_length=120)


class ReminderPayload(BaseModel):
    task: str = Field(min_length=1, max_length=300)
    trigger_at: str = Field(min_length=1, max_length=64)


class MemoryPayload(BaseModel):
    fact: str = Field(min_length=1, max_length=1000)
    category: str = Field(default="general", pattern=r"^(preference|work|personal|general)$")




class PreferencesPayload(BaseModel):
    address_as: str | None = Field(default=None, min_length=1, max_length=40)
    persona_mode: str | None = Field(
        default=None,
        pattern=r"^(friday_classic|tactical_brief|deep_architect|witty_banter)$",
    )
    home_city: str | None = Field(default=None, max_length=80)
    voice_name: str | None = Field(default=None, pattern=r"^(Charon|Orus|Iapetus|Fenrir|Ryan)$")
    voice_rate: float | None = Field(default=None, ge=0.6, le=1.6)
    voice_pitch: float | None = Field(default=None, ge=0.6, le=1.5)
    proactive_briefings: bool | None = None




@router.get("/api/notes")
def list_notes(user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    return {"success": True, "notes": orchestrator.memory.list_notes(user_id)}


@router.post("/api/notes")
def create_note(body: NotePayload, user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    return {"success": True, "note": orchestrator.memory.save_note(user_id, body.title, body.content)}


@router.delete("/api/notes/{note_id}")
def delete_note(note_id: int, user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    return {"success": orchestrator.memory.delete_note(user_id, note_id)}


@router.get("/api/tasks")
def list_tasks(user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    return {"success": True, "tasks": orchestrator.memory.list_tasks(user_id, include_completed=True)}


@router.post("/api/tasks")
def create_task(body: TaskPayload, user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    return {"success": True, "task": orchestrator.memory.add_task(user_id, body.task, body.priority, body.due_date)}


@router.patch("/api/tasks/{task_id}")
def update_task(task_id: int, body: TaskUpdatePayload, user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    return {"success": orchestrator.memory.complete_task(user_id, task_id, body.completed)}


@router.delete("/api/tasks/{task_id}")
def delete_task(task_id: int, user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    return {"success": orchestrator.memory.delete_task(user_id, task_id)}


@router.get("/api/contacts")
def list_contacts(q: str = "", user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    return {"success": True, "contacts": orchestrator.memory.find_contacts(user_id, q)}


@router.post("/api/contacts")
def create_contact(body: ContactPayload, user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    return {"success": True, "contact": orchestrator.memory.add_contact(user_id, body.name, body.phone, body.email)}


@router.get("/api/reminders")
def list_reminders(user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    due = orchestrator.memory.pop_due_reminders(user_id)
    pending = orchestrator.memory.list_reminders(user_id, pending_only=True)
    return {"success": True, "reminders": pending, "due_now": due}


@router.post("/api/reminders")
def create_reminder(body: ReminderPayload, user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    return {"success": True, "reminder": orchestrator.memory.add_reminder(user_id, body.task, body.trigger_at)}


@router.get("/api/memories")
def list_memories(user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    return {"success": True, "memories": orchestrator.memory.list_memories(user_id)}


@router.post("/api/memories")
def add_memory(body: MemoryPayload, user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    return {"success": True, "memory": orchestrator.memory.remember(user_id, body.fact, body.category)}


@router.delete("/api/memories/{memory_id}")
def delete_memory(memory_id: int, user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    return {"success": orchestrator.memory.delete_memory(user_id, memory_id)}


@router.get("/api/conversations")
def list_conversations(user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    return {"success": True, "conversations": orchestrator.memory.list_conversations(user_id)}


@router.get("/api/conversations/{conversation_id}/messages")
def get_messages(conversation_id: str, user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    return {"success": True, "messages": orchestrator.memory.get_recent_messages(user_id, conversation_id, limit=50)}


@router.get("/api/preferences")
def get_preferences(user_id: str = Depends(get_current_user_id)) -> dict[str, Any]:
    return {
        "success": True,
        "preferences": orchestrator.memory.get_preferences(user_id),
        "modes": [
            {"id": m.id, "label": m.label, "description": m.description}
            for m in PERSONA_MODES.values()
        ],
        "voices": [
            {"id": vid, "description": desc}
            for vid, desc in FRIDAY_VOICES.items()
        ],
    }


@router.patch("/api/preferences")
def update_preferences(
    body: PreferencesPayload,
    user_id: str = Depends(get_current_user_id),
) -> dict[str, Any]:
    updated = orchestrator.memory.update_preferences(
        user_id,
        address_as=body.address_as,
        persona_mode=body.persona_mode,
        home_city=body.home_city,
        voice_name=body.voice_name,
        voice_rate=body.voice_rate,
        voice_pitch=body.voice_pitch,
        proactive_briefings=body.proactive_briefings,
    )
    return {"success": True, "preferences": updated}


