package com.friday.assistant.data.model

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonObject

@Serializable
data class ImageAttachmentDto(
    @SerialName("mime_type") val mimeType: String = "image/jpeg",
    @SerialName("data_base64") val dataBase64: String,
)

@Serializable
data class CommandPayload(
    val command: String,
    @SerialName("conversation_id") val conversationId: String? = null,
    val model: String = "auto",
    val platform: String = "android",
    val timezone: String? = null,
    val capabilities: List<String> = listOf(
        "open_url",
        "reminder",
        "android_set_alarm",
        "android_open_app",
        "android_dial_call",
        "android_send_sms",
        "android_share_text",
    ),
    val images: List<ImageAttachmentDto> = emptyList(),
)

@Serializable
data class StreamEvent(
    val type: String,
    @SerialName("turn_id") val turnId: String? = null,
    val state: String? = null,
    val seq: Int? = null,
    val text: String? = null,
    val name: String? = null,
    val reply: String? = null,
    val model: String? = null,
    val provider: String? = null,
    @SerialName("conversation_id") val conversationId: String? = null,
    @SerialName("mime_type") val mimeType: String? = null,
    @SerialName("audio_base64") val audioBase64: String? = null,
    val action: JsonObject? = null,
    val actions: List<JsonObject>? = null,
    val error: String? = null,
)

@Serializable
data class DuplexClientFrame(
    val type: String,
    @SerialName("turn_id") val turnId: String? = null,
    val command: String? = null,
    @SerialName("audio_base64") val audioBase64: String? = null,
    val filename: String? = null,
    @SerialName("mime_type") val mimeType: String? = null,
    @SerialName("conversation_id") val conversationId: String? = null,
    val model: String? = null,
    val platform: String? = null,
    val timezone: String? = null,
    val capabilities: List<String>? = null,
    val images: List<ImageAttachmentDto>? = null,
    val speak: Boolean? = null,
    @SerialName("voice_name") val voiceName: String? = null,
)

@Serializable
data class ModelInfo(
    val id: String,
    val provider: String,
    val model: String,
    val tier: String,
    val label: String,
)

@Serializable
data class ModelsResponse(
    val success: Boolean = true,
    @SerialName("ai_enabled") val aiEnabled: Boolean = false,
    val models: List<ModelInfo> = emptyList(),
)

@Serializable
data class NoteItem(
    val id: Int,
    val title: String,
    val content: String,
    @SerialName("created_at") val createdAt: String = "",
)

@Serializable
data class NotesResponse(
    val success: Boolean = true,
    val notes: List<NoteItem> = emptyList(),
)

@Serializable
data class TaskItem(
    val id: Int,
    val task: String,
    val priority: Int = 1,
    @SerialName("due_date") val dueDate: String = "",
    val completed: Boolean = false,
)

@Serializable
data class TasksResponse(
    val success: Boolean = true,
    val tasks: List<TaskItem> = emptyList(),
)

@Serializable
data class MemoryItem(
    val id: Int,
    val fact: String,
    val category: String = "general",
)

@Serializable
data class MemoriesResponse(
    val success: Boolean = true,
    val memories: List<MemoryItem> = emptyList(),
)

@Serializable
data class AuthPayload(
    val username: String,
    val password: String,
)

@Serializable
data class UserDto(
    val id: String,
    val username: String,
    @SerialName("display_name") val displayName: String = "",
)

@Serializable
data class AuthResponse(
    val success: Boolean = false,
    val token: String = "",
    val user: UserDto? = null,
)

@Serializable
data class SpeakRequest(
    val text: String,
    @SerialName("voice_name") val voiceName: String = "Charon",
)

@Serializable
data class SpeakResponse(
    val success: Boolean = false,
    @SerialName("mime_type") val mimeType: String = "audio/wav",
    @SerialName("audio_base64") val audioBase64: String = "",
)

@Serializable
data class TranscribeRequest(
    @SerialName("audio_base64") val audioBase64: String,
    val filename: String = "voice.m4a",
    @SerialName("mime_type") val mimeType: String = "audio/mp4",
)

@Serializable
data class TranscribeResponse(
    val success: Boolean = false,
    val text: String = "",
)

data class ChatMessage(
    val id: Long,
    val userText: String,
    val assistantText: String,
    val model: String = "",
    val hasImage: Boolean = false,
)
