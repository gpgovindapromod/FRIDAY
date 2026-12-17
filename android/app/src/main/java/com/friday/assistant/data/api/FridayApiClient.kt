package com.friday.assistant.data.api

import com.friday.assistant.data.local.SessionStore
import com.friday.assistant.data.model.AuthPayload
import com.friday.assistant.data.model.AuthResponse
import com.friday.assistant.data.model.CommandPayload
import com.friday.assistant.data.model.DuplexClientFrame
import com.friday.assistant.data.model.ImageAttachmentDto
import com.friday.assistant.data.model.MemoriesResponse
import com.friday.assistant.data.model.MemoryItem
import com.friday.assistant.data.model.ModelInfo
import com.friday.assistant.data.model.ModelsResponse
import com.friday.assistant.data.model.NoteItem
import com.friday.assistant.data.model.NotesResponse
import com.friday.assistant.data.model.SpeakRequest
import com.friday.assistant.data.model.SpeakResponse
import com.friday.assistant.data.model.StreamEvent
import com.friday.assistant.data.model.TaskItem
import com.friday.assistant.data.model.TasksResponse
import com.friday.assistant.data.model.TranscribeRequest
import com.friday.assistant.data.model.TranscribeResponse
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.flowOn
import kotlinx.coroutines.withContext
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import java.net.URLEncoder
import java.util.concurrent.TimeUnit

class FridayApiClient(private val session: SessionStore) {
    private val json = Json {
        ignoreUnknownKeys = true
        encodeDefaults = true
    }

    private val client = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(90, TimeUnit.SECONDS)
        .pingInterval(25, TimeUnit.SECONDS)
        .build()

    inner class DuplexSocketHandle(
        private val webSocket: WebSocket,
    ) {
        fun sendBargeIn() {
            webSocket.send(json.encodeToString(DuplexClientFrame(type = "barge_in")))
        }

        fun sendAudioTurn(
            turnId: String,
            audioBytes: ByteArray,
            conversationId: String?,
            model: String,
            timezone: String?,
            speak: Boolean = true,
        ) {
            val b64 = android.util.Base64.encodeToString(audioBytes, android.util.Base64.NO_WRAP)
            val frame = DuplexClientFrame(
                type = "audio_turn",
                turnId = turnId,
                audioBase64 = b64,
                filename = "duplex_turn.wav",
                mimeType = "audio/wav",
                conversationId = conversationId,
                model = model,
                platform = "android",
                timezone = timezone,
                capabilities = listOf(
                    "open_url",
                    "reminder",
                    "android_set_alarm",
                    "android_open_app",
                    "android_dial_call",
                    "android_send_sms",
                    "android_share_text",
                ),
                speak = speak,
            )
            webSocket.send(json.encodeToString(frame))
        }

        fun sendTextTurn(
            turnId: String,
            command: String,
            conversationId: String?,
            model: String,
            timezone: String?,
            images: List<ImageAttachmentDto> = emptyList(),
            speak: Boolean = true,
        ) {
            val frame = DuplexClientFrame(
                type = "text_turn",
                turnId = turnId,
                command = command,
                conversationId = conversationId,
                model = model,
                platform = "android",
                timezone = timezone,
                capabilities = listOf(
                    "open_url",
                    "reminder",
                    "android_set_alarm",
                    "android_open_app",
                    "android_dial_call",
                    "android_send_sms",
                    "android_share_text",
                ),
                images = images,
                speak = speak,
            )
            webSocket.send(json.encodeToString(frame))
        }

        fun close() {
            runCatching { webSocket.close(1000, "User closed") }
        }
    }

    fun openDuplexSession(
        onEvent: (StreamEvent) -> Unit,
        onConnectionChange: (Boolean) -> Unit,
    ): DuplexSocketHandle {
        val base = session.serverUrl.trimEnd('/')
        val wsBase = when {
            base.startsWith("https://") -> "wss://${base.removePrefix("https://")}"
            base.startsWith("http://") -> "ws://${base.removePrefix("http://")}"
            else -> base
        }
        val tok = session.jwtToken.trim()
        val url = if (tok.isNotBlank()) {
            "$wsBase/ws/assistant?token=${URLEncoder.encode(tok, "UTF-8")}"
        } else {
            "$wsBase/ws/assistant"
        }
        val req = Request.Builder().url(url).build()
        val ws = client.newWebSocket(
            req,
            object : WebSocketListener() {
                override fun onOpen(webSocket: WebSocket, response: Response) {
                    onConnectionChange(true)
                }

                override fun onMessage(webSocket: WebSocket, text: String) {
                    runCatching { json.decodeFromString<StreamEvent>(text) }
                        .onSuccess { onEvent(it) }
                }

                override fun onClosing(webSocket: WebSocket, code: Int, reason: String) {
                    onConnectionChange(false)
                }

                override fun onClosed(webSocket: WebSocket, code: Int, reason: String) {
                    onConnectionChange(false)
                }

                override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
                    onConnectionChange(false)
                    onEvent(StreamEvent(type = "error", error = t.message ?: "WebSocket disconnected"))
                }
            },
        )
        return DuplexSocketHandle(ws)
    }

    private val jsonMedia = "application/json; charset=utf-8".toMediaType()

    private fun Request.Builder.withAuth(): Request.Builder {
        val tok = session.jwtToken
        if (tok.isNotBlank()) addHeader("Authorization", "Bearer $tok")
        return this
    }

    fun streamCommand(payload: CommandPayload): Flow<StreamEvent> = flow {
        val reqBody = json.encodeToString(payload).toRequestBody(jsonMedia)
        val req = Request.Builder()
            .url("${session.serverUrl}/api/chat/stream")
            .withAuth()
            .post(reqBody)
            .build()

        client.newCall(req).execute().use { resp ->
            if (!resp.isSuccessful) {
                emit(StreamEvent(type = "error", error = "HTTP ${resp.code}"))
                return@use
            }
            val source = resp.body?.source() ?: return@use
            while (!source.exhausted()) {
                val line = source.readUtf8Line() ?: break
                if (!line.startsWith("data:")) continue
                val raw = line.removePrefix("data:").trim()
                if (raw.isEmpty()) continue
                runCatching { json.decodeFromString<StreamEvent>(raw) }
                    .onSuccess { emit(it) }
            }
        }
    }.flowOn(Dispatchers.IO)

    suspend fun fetchModels(): List<ModelInfo> = withContext(Dispatchers.IO) {
        runCatching {
            val req = Request.Builder().url("${session.serverUrl}/api/models").withAuth().get().build()
            client.newCall(req).execute().use { res ->
                val body = res.body?.string() ?: return@use emptyList()
                json.decodeFromString<ModelsResponse>(body).models
            }
        }.getOrDefault(emptyList())
    }

    suspend fun fetchNotes(): List<NoteItem> = withContext(Dispatchers.IO) {
        runCatching {
            val req = Request.Builder().url("${session.serverUrl}/api/notes").withAuth().get().build()
            client.newCall(req).execute().use { res ->
                val body = res.body?.string() ?: return@use emptyList()
                json.decodeFromString<NotesResponse>(body).notes
            }
        }.getOrDefault(emptyList())
    }

    suspend fun fetchTasks(): List<TaskItem> = withContext(Dispatchers.IO) {
        runCatching {
            val req = Request.Builder().url("${session.serverUrl}/api/tasks").withAuth().get().build()
            client.newCall(req).execute().use { res ->
                val body = res.body?.string() ?: return@use emptyList()
                json.decodeFromString<TasksResponse>(body).tasks
            }
        }.getOrDefault(emptyList())
    }

    suspend fun toggleTask(taskId: Int, completed: Boolean) = withContext(Dispatchers.IO) {
        runCatching {
            val req = Request.Builder()
                .url("${session.serverUrl}/api/tasks/$taskId")
                .withAuth()
                .patch("""{"completed":$completed}""".toRequestBody(jsonMedia))
                .build()
            client.newCall(req).execute().close()
        }
    }

    suspend fun fetchMemories(): List<MemoryItem> = withContext(Dispatchers.IO) {
        runCatching {
            val req = Request.Builder().url("${session.serverUrl}/api/memories").withAuth().get().build()
            client.newCall(req).execute().use { res ->
                val body = res.body?.string() ?: return@use emptyList()
                json.decodeFromString<MemoriesResponse>(body).memories
            }
        }.getOrDefault(emptyList())
    }

    suspend fun synthesizeSpeech(text: String, voiceName: String = "Charon"): Pair<ByteArray, String>? =
        withContext(Dispatchers.IO) {
            runCatching {
                val reqBody = json.encodeToString(SpeakRequest(text, voiceName)).toRequestBody(jsonMedia)
                val req = Request.Builder()
                    .url("${session.serverUrl}/api/audio/speak")
                    .withAuth()
                    .post(reqBody)
                    .build()
                client.newCall(req).execute().use { res ->
                    if (!res.isSuccessful) return@use null
                    val raw = res.body?.string() ?: return@use null
                    val decoded = json.decodeFromString<SpeakResponse>(raw)
                    if (decoded.audioBase64.isBlank()) null
                    else android.util.Base64.decode(decoded.audioBase64, android.util.Base64.DEFAULT) to decoded.mimeType
                }
            }.getOrNull()
        }

    suspend fun transcribeAudio(
        audioBytes: ByteArray,
        filename: String = "voice.m4a",
        mimeType: String = "audio/mp4",
    ): String? = withContext(Dispatchers.IO) {
        runCatching {
            val b64 = android.util.Base64.encodeToString(audioBytes, android.util.Base64.NO_WRAP)
            val reqBody = json.encodeToString(TranscribeRequest(b64, filename, mimeType)).toRequestBody(jsonMedia)
            val req = Request.Builder()
                .url("${session.serverUrl}/api/audio/transcribe")
                .withAuth()
                .post(reqBody)
                .build()
            client.newCall(req).execute().use { res ->
                if (!res.isSuccessful) return@use null
                val raw = res.body?.string() ?: return@use null
                json.decodeFromString<TranscribeResponse>(raw).text.trim().ifEmpty { null }
            }
        }.getOrNull()
    }

    suspend fun authenticate(mode: String, username: String, password: String): Result<AuthResponse> =
        withContext(Dispatchers.IO) {
            runCatching {
                val reqBody = json.encodeToString(AuthPayload(username, password)).toRequestBody(jsonMedia)
                val req = Request.Builder()
                    .url("${session.serverUrl}/api/auth/$mode")
                    .post(reqBody)
                    .build()
                client.newCall(req).execute().use { res ->
                    val raw = res.body?.string() ?: error("Empty response")
                    if (!res.isSuccessful) error("Auth failed (${res.code})")
                    json.decodeFromString<AuthResponse>(raw)
                }
            }
        }
}
