package com.friday.assistant.ui.screens

import android.net.Uri
import android.util.Base64
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.AddPhotoAlternate
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Layers
import androidx.compose.material.icons.filled.Mic
import androidx.compose.material.icons.filled.RadioButtonUnchecked
import androidx.compose.material.icons.filled.Send
import androidx.compose.material.icons.filled.Stop
import androidx.compose.material.icons.filled.VolumeOff
import androidx.compose.material.icons.filled.VolumeUp
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.friday.assistant.actions.DeviceActionExecutor
import com.friday.assistant.actions.PendingConfirmation
import com.friday.assistant.data.api.FridayApiClient
import com.friday.assistant.data.local.SessionStore
import com.friday.assistant.data.model.ChatMessage
import com.friday.assistant.data.model.CommandPayload
import com.friday.assistant.data.model.ImageAttachmentDto
import com.friday.assistant.data.model.MemoryItem
import com.friday.assistant.data.model.ModelInfo
import com.friday.assistant.data.model.NoteItem
import com.friday.assistant.data.model.StreamEvent
import com.friday.assistant.data.model.TaskItem
import com.friday.assistant.ui.components.VoiceOrbCanvas
import com.friday.assistant.ui.theme.FridayBg
import com.friday.assistant.ui.theme.FridayCard
import com.friday.assistant.ui.theme.FridayCyan
import com.friday.assistant.ui.theme.FridayMuted
import com.friday.assistant.ui.theme.FridayPanel
import com.friday.assistant.ui.theme.FridayPurple
import com.friday.assistant.ui.theme.FridayText
import com.friday.assistant.voice.VoiceEngine
import com.friday.assistant.voice.VoiceState
import kotlinx.coroutines.launch
import java.util.TimeZone

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun CockpitScreen(
    session: SessionStore,
    api: FridayApiClient,
    voiceEngine: VoiceEngine,
    actionExecutor: DeviceActionExecutor,
    onBindVoiceSubmit: ((String) -> Unit) -> Unit,
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()

    val voiceState by voiceEngine.state.collectAsState()
    val transcript by voiceEngine.transcript.collectAsState()
    val rmsLevel by voiceEngine.rmsLevel.collectAsState()

    val messages = remember { mutableStateListOf<ChatMessage>() }
    var inputText by remember { mutableStateOf("") }
    var voiceOutputEnabled by remember { mutableStateOf(true) }
    var duplexEnabled by remember { mutableStateOf(false) }
    var duplexConnected by remember { mutableStateOf(false) }
    var duplexSocket by remember { mutableStateOf<FridayApiClient.DuplexSocketHandle?>(null) }
    var currentTurnId by remember { mutableStateOf<String?>(null) }
    val duplexTurnMsgs = remember { mutableMapOf<String, Long>() }
    val duplexTurnText = remember { mutableMapOf<String, String>() }
    var conversationId by remember { mutableStateOf<String?>(null) }
    var selectedModel by remember { mutableStateOf(session.selectedModel) }
    var models by remember { mutableStateOf<List<ModelInfo>>(emptyList()) }
    var modelMenuOpen by remember { mutableStateOf(false) }
    var activeTool by remember { mutableStateOf("") }
    var pendingImageBase64 by remember { mutableStateOf<String?>(null) }
    var pendingConfirmation by remember { mutableStateOf<PendingConfirmation?>(null) }

    var vaultOpen by remember { mutableStateOf(false) }
    var vaultTab by remember { mutableStateOf("tasks") }
    var notes by remember { mutableStateOf<List<NoteItem>>(emptyList()) }
    var tasks by remember { mutableStateOf<List<TaskItem>>(emptyList()) }
    var memories by remember { mutableStateOf<List<MemoryItem>>(emptyList()) }

    fun refreshVault() {
        scope.launch {
            notes = api.fetchNotes()
            tasks = api.fetchTasks()
            memories = api.fetchMemories()
        }
    }

    fun handleDuplexEvent(ev: StreamEvent) {
        val turnId = ev.turnId
        if (turnId != null && currentTurnId != null && turnId != currentTurnId) return

        when (ev.type) {
            "transcript" -> {
                val spoken = ev.text.orEmpty().trim()
                if (spoken.isEmpty() || turnId == null) return
                if (!duplexTurnMsgs.containsKey(turnId)) {
                    val msgId = System.currentTimeMillis()
                    duplexTurnMsgs[turnId] = msgId
                    duplexTurnText[turnId] = ""
                    messages.add(
                        0,
                        ChatMessage(
                            id = msgId,
                            userText = spoken,
                            assistantText = "",
                            model = selectedModel,
                        ),
                    )
                }
            }
            "turn_state" -> {
                when (ev.state) {
                    "transcribing" -> voiceEngine.setProcessing("Transcribing...")
                    "thinking" -> voiceEngine.setProcessing("Thinking...")
                    "idle" -> if (voiceState != VoiceState.SPEAKING) {
                        if (duplexEnabled) voiceEngine.setListening("Live Duplex listening...")
                        else voiceEngine.setIdle()
                    }
                }
            }
            "token" -> {
                if (turnId == null) return
                val msgId = duplexTurnMsgs[turnId] ?: return
                val updated = (duplexTurnText[turnId] ?: "") + ev.text.orEmpty()
                duplexTurnText[turnId] = updated
                val idx = messages.indexOfFirst { it.id == msgId }
                if (idx >= 0) messages[idx] = messages[idx].copy(assistantText = updated)
            }
            "tool_call" -> {
                activeTool = ev.name.orEmpty()
                voiceEngine.setProcessing("Running ${ev.name}...")
            }
            "tool_result" -> activeTool = ""
            "audio_chunk" -> {
                val b64 = ev.audioBase64
                if (voiceOutputEnabled && !b64.isNullOrBlank()) {
                    val bytes = Base64.decode(b64, Base64.DEFAULT)
                    voiceEngine.enqueueAudioBytes(bytes, ev.mimeType ?: "audio/wav")
                }
            }
            "done" -> {
                activeTool = ""
                conversationId = ev.conversationId ?: conversationId
                if (turnId != null) {
                    val msgId = duplexTurnMsgs[turnId]
                    val finalReply = ev.reply ?: duplexTurnText[turnId].orEmpty()
                    val idx = if (msgId != null) messages.indexOfFirst { it.id == msgId } else -1
                    if (idx >= 0) {
                        messages[idx] = messages[idx].copy(
                            assistantText = finalReply,
                            model = ev.model ?: selectedModel,
                        )
                    }
                    if (!voiceOutputEnabled && voiceState != VoiceState.SPEAKING) {
                        if (duplexEnabled) voiceEngine.setListening("Live Duplex listening...")
                        else voiceEngine.setIdle()
                    }
                }
                ev.action?.let { act ->
                    if (actionExecutor.needsConfirmation(act)) {
                        pendingConfirmation = PendingConfirmation(actionExecutor.describe(act), act)
                    } else {
                        actionExecutor.execute(act)
                    }
                }
                refreshVault()
            }
            "interrupted" -> {
                activeTool = ""
                voiceEngine.stopSpeaking()
                if (duplexEnabled) voiceEngine.setListening("Interrupted — listening...")
            }
            "error" -> {
                activeTool = ""
                val err = ev.error ?: "Duplex error"
                val msgId = if (turnId != null) duplexTurnMsgs[turnId] else null
                val idx = if (msgId != null) messages.indexOfFirst { it.id == msgId } else -1
                if (idx >= 0) messages[idx] = messages[idx].copy(assistantText = err)
                if (duplexEnabled) voiceEngine.setListening(err) else voiceEngine.setIdle()
            }
        }
    }

    fun stopDuplexSession() {
        voiceEngine.stopDuplexMode()
        voiceEngine.stopSpeaking()
        duplexSocket?.close()
        duplexSocket = null
        duplexEnabled = false
        duplexConnected = false
        currentTurnId = null
        duplexTurnMsgs.clear()
        duplexTurnText.clear()
        voiceEngine.setIdle()
    }

    fun toggleDuplex() {
        if (duplexEnabled) {
            stopDuplexSession()
            return
        }
        val handle = api.openDuplexSession(
            onEvent = { ev -> scope.launch { handleDuplexEvent(ev) } },
            onConnectionChange = { connected -> scope.launch { duplexConnected = connected } },
        )
        duplexSocket = handle
        val started = voiceEngine.startDuplexMode(
            onBargeIn = {
                scope.launch {
                    voiceEngine.stopSpeaking()
                    handle.sendBargeIn()
                    activeTool = ""
                    voiceEngine.setListening("Interrupted — listening...")
                }
            },
            onUtterance = { wavBytes ->
                scope.launch {
                    val tid = "turn_${System.currentTimeMillis()}"
                    currentTurnId = tid
                    voiceEngine.stopSpeaking()
                    handle.sendAudioTurn(
                        turnId = tid,
                        audioBytes = wavBytes,
                        conversationId = conversationId,
                        model = selectedModel,
                        timezone = TimeZone.getDefault().id,
                        speak = voiceOutputEnabled,
                    )
                }
            },
        )
        if (!started) {
            handle.close()
            duplexSocket = null
            duplexEnabled = false
            duplexConnected = false
        } else {
            duplexEnabled = true
        }
    }

    DisposableEffect(Unit) {
        onDispose {
            stopDuplexSession()
        }
    }

    fun sendCommand(raw: String) {
        val cmd = raw.trim()
        val img = pendingImageBase64
        if (cmd.isEmpty() && img == null) return

        if (duplexEnabled && duplexSocket != null) {
            val tid = "turn_${System.currentTimeMillis()}"
            currentTurnId = tid
            val msgId = System.currentTimeMillis()
            duplexTurnMsgs[tid] = msgId
            duplexTurnText[tid] = ""
            messages.add(
                0,
                ChatMessage(
                    id = msgId,
                    userText = cmd.ifEmpty { "[Image attached]" },
                    assistantText = "",
                    model = selectedModel,
                    hasImage = img != null,
                ),
            )
            pendingImageBase64 = null
            voiceEngine.stopSpeaking()
            voiceEngine.setProcessing(cmd.ifEmpty { "Analyzing image..." })
            duplexSocket?.sendTextTurn(
                turnId = tid,
                command = cmd.ifEmpty { "Analyze this image" },
                conversationId = conversationId,
                model = selectedModel,
                timezone = TimeZone.getDefault().id,
                images = if (img != null) listOf(ImageAttachmentDto(dataBase64 = img)) else emptyList(),
                speak = voiceOutputEnabled,
            )
            return
        }

        val msgId = System.currentTimeMillis()
        messages.add(
            0,
            ChatMessage(
                id = msgId,
                userText = cmd.ifEmpty { "[Image attached]" },
                assistantText = "",
                model = selectedModel,
                hasImage = img != null,
            ),
        )
        pendingImageBase64 = null
        voiceEngine.setProcessing(cmd.ifEmpty { "Analyzing image..." })
        activeTool = ""

        val payload = CommandPayload(
            command = cmd.ifEmpty { "Analyze this image" },
            conversationId = conversationId,
            model = selectedModel,
            timezone = TimeZone.getDefault().id,
            images = if (img != null) listOf(ImageAttachmentDto(dataBase64 = img)) else emptyList(),
        )

        scope.launch {
            var accumulated = ""
            var finalReply = ""
            api.streamCommand(payload).collect { ev ->
                when (ev.type) {
                    "token" -> {
                        accumulated += ev.text.orEmpty()
                        val idx = messages.indexOfFirst { it.id == msgId }
                        if (idx >= 0) messages[idx] = messages[idx].copy(assistantText = accumulated)
                    }
                    "tool_call" -> {
                        activeTool = ev.name.orEmpty()
                        voiceEngine.setProcessing("Running ${ev.name}...")
                    }
                    "tool_result" -> activeTool = ""
                    "done" -> {
                        finalReply = ev.reply ?: accumulated
                        conversationId = ev.conversationId ?: conversationId
                        val idx = messages.indexOfFirst { it.id == msgId }
                        if (idx >= 0) {
                            messages[idx] = messages[idx].copy(
                                assistantText = finalReply,
                                model = ev.model ?: selectedModel,
                            )
                        }
                        ev.action?.let { act ->
                            if (actionExecutor.needsConfirmation(act)) {
                                pendingConfirmation = PendingConfirmation(actionExecutor.describe(act), act)
                            } else {
                                actionExecutor.execute(act)
                            }
                        }
                        refreshVault()
                        if (voiceOutputEnabled && finalReply.isNotBlank()) {
                            val audio = api.synthesizeSpeech(finalReply)
                            if (audio == null || !voiceEngine.playAudioBytes(audio.first, audio.second)) {
                                voiceEngine.speak(finalReply)
                            }
                        } else {
                            voiceEngine.setIdle()
                        }
                    }
                    "error" -> {
                        val err = ev.error ?: "Failed to reach FRIDAY server"
                        val idx = messages.indexOfFirst { it.id == msgId }
                        if (idx >= 0) messages[idx] = messages[idx].copy(assistantText = err)
                        voiceEngine.setIdle()
                    }
                }
            }
        }
    }

    val imagePicker = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { uri: Uri? ->
        if (uri == null) return@rememberLauncherForActivityResult
        runCatching {
            context.contentResolver.openInputStream(uri)?.use { stream ->
                val bytes = stream.readBytes()
                pendingImageBase64 = Base64.encodeToString(bytes, Base64.NO_WRAP)
            }
        }
    }

    LaunchedEffect(Unit) {
        onBindVoiceSubmit { spoken -> sendCommand(spoken) }
        voiceEngine.setRecordedAudioHandler { bytes ->
            scope.launch {
                val transcript = api.transcribeAudio(bytes)
                if (!transcript.isNullOrBlank()) {
                    sendCommand(transcript)
                } else {
                    voiceEngine.setIdle()
                }
            }
        }
        models = api.fetchModels()
        refreshVault()
    }

    Scaffold(
        containerColor = FridayBg,
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .background(
                    Brush.verticalGradient(listOf(Color(0xFF15172E), FridayBg))
                )
                .padding(padding)
                .imePadding()
                .padding(horizontal = 16.dp, vertical = 12.dp),
        ) {
            // Top bar
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Column {
                    Text(
                        text = "F.R.I.D.A.Y.",
                        color = FridayCyan,
                        fontSize = 18.sp,
                        fontWeight = FontWeight.Bold,
                        letterSpacing = 2.sp,
                    )
                    Text(
                        text = if (activeTool.isNotEmpty()) "Running $activeTool..." else "Pocket Neural Cockpit",
                        color = FridayMuted,
                        fontSize = 11.sp,
                    )
                }

                Row(verticalAlignment = Alignment.CenterVertically) {
                    FilterChip(
                        selected = duplexEnabled,
                        onClick = { toggleDuplex() },
                        label = {
                            Text(
                                text = when {
                                    duplexEnabled && duplexConnected -> "Live"
                                    duplexEnabled -> "Sync..."
                                    else -> "Duplex"
                                },
                                fontSize = 11.sp,
                            )
                        },
                    )
                    Spacer(Modifier.width(6.dp))
                    Box {
                        FilterChip(
                            selected = true,
                            onClick = { modelMenuOpen = true },
                            label = { Text(selectedModel.substringAfter(":"), fontSize = 11.sp) },
                        )
                        DropdownMenu(expanded = modelMenuOpen, onDismissRequest = { modelMenuOpen = false }) {
                            listOf("auto" to "Auto Router", "reasoning" to "Deep Reasoning", "offline" to "Offline Rules")
                                .forEach { (id, label) ->
                                    DropdownMenuItem(
                                        text = { Text(label) },
                                        onClick = {
                                            selectedModel = id
                                            session.selectedModel = id
                                            modelMenuOpen = false
                                        },
                                    )
                                }
                            models.forEach { m ->
                                DropdownMenuItem(
                                    text = { Text(m.label) },
                                    onClick = {
                                        selectedModel = m.id
                                        session.selectedModel = m.id
                                        modelMenuOpen = false
                                    },
                                )
                            }
                        }
                    }
                    IconButton(onClick = {
                        voiceOutputEnabled = !voiceOutputEnabled
                        if (!voiceOutputEnabled) voiceEngine.stopSpeaking()
                    }) {
                        Icon(
                            imageVector = if (voiceOutputEnabled) Icons.Default.VolumeUp else Icons.Default.VolumeOff,
                            contentDescription = "Toggle voice",
                            tint = if (voiceOutputEnabled) FridayCyan else FridayMuted,
                        )
                    }
                    IconButton(onClick = {
                        refreshVault()
                        vaultOpen = true
                    }) {
                        Icon(Icons.Default.Layers, contentDescription = "Vault & Settings", tint = FridayCyan)
                    }
                }
            }

            // Orb centerpiece
            Column(
                modifier = Modifier.fillMaxWidth(),
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                VoiceOrbCanvas(
                    state = voiceState,
                    rmsLevel = rmsLevel,
                    onClick = {
                        when {
                            duplexEnabled && voiceState == VoiceState.SPEAKING -> {
                                voiceEngine.stopSpeaking()
                                duplexSocket?.sendBargeIn()
                                voiceEngine.setListening("Interrupted — listening...")
                            }
                            duplexEnabled -> stopDuplexSession()
                            voiceState == VoiceState.SPEAKING -> voiceEngine.stopSpeaking()
                            voiceState == VoiceState.LISTENING -> voiceEngine.stopListening()
                            else -> voiceEngine.startListening()
                        }
                    },
                )
                Text(
                    text = transcript,
                    color = FridayCyan,
                    fontSize = 12.sp,
                    maxLines = 2,
                )
            }

            Spacer(Modifier.height(10.dp))

            // Conversation stream
            LazyColumn(
                modifier = Modifier
                    .weight(1f)
                    .fillMaxWidth(),
                reverseLayout = true,
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                items(messages, key = { it.id }) { msg ->
                    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Box(
                            modifier = Modifier.fillMaxWidth(),
                            contentAlignment = Alignment.CenterEnd,
                        ) {
                            Text(
                                text = msg.userText,
                                color = FridayText,
                                fontSize = 14.sp,
                                modifier = Modifier
                                    .clip(RoundedCornerShape(14.dp, 14.dp, 4.dp, 14.dp))
                                    .background(FridayCyan.copy(alpha = 0.16f))
                                    .border(1.dp, FridayCyan.copy(alpha = 0.35f), RoundedCornerShape(14.dp, 14.dp, 4.dp, 14.dp))
                                    .padding(horizontal = 12.dp, vertical = 8.dp),
                            )
                        }
                        Box(
                            modifier = Modifier.fillMaxWidth(),
                            contentAlignment = Alignment.CenterStart,
                        ) {
                            Column(
                                modifier = Modifier
                                    .clip(RoundedCornerShape(14.dp, 14.dp, 14.dp, 4.dp))
                                    .background(FridayCard)
                                    .border(1.dp, Color.White.copy(alpha = 0.08f), RoundedCornerShape(14.dp, 14.dp, 14.dp, 4.dp))
                                    .padding(horizontal = 14.dp, vertical = 10.dp),
                            ) {
                                Text(
                                    text = "FRIDAY · ${msg.model}",
                                    color = FridayPurple,
                                    fontSize = 10.sp,
                                    fontWeight = FontWeight.SemiBold,
                                )
                                Spacer(Modifier.height(4.dp))
                                Text(
                                    text = msg.assistantText.ifEmpty { "..." },
                                    color = FridayText,
                                    fontSize = 14.sp,
                                    lineHeight = 20.sp,
                                )
                            }
                        }
                    }
                }
            }

            Spacer(Modifier.height(8.dp))

            if (pendingImageBase64 != null) {
                Text(
                    text = "Image attached for vision analysis",
                    color = FridayCyan,
                    fontSize = 11.sp,
                    modifier = Modifier.padding(bottom = 4.dp),
                )
            }

            // Input bar
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(18.dp))
                    .background(FridayPanel)
                    .border(1.dp, FridayCyan.copy(alpha = 0.28f), RoundedCornerShape(18.dp))
                    .padding(horizontal = 8.dp, vertical = 6.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                IconButton(onClick = { imagePicker.launch("image/*") }) {
                    Icon(Icons.Default.AddPhotoAlternate, contentDescription = "Attach image", tint = FridayMuted)
                }
                OutlinedTextField(
                    value = inputText,
                    onValueChange = { inputText = it },
                    placeholder = { Text("Ask FRIDAY anything...", fontSize = 14.sp) },
                    modifier = Modifier.weight(1f),
                    singleLine = true,
                )
                Spacer(Modifier.width(6.dp))
                IconButton(
                    onClick = {
                        if (voiceState == VoiceState.LISTENING) voiceEngine.stopListening()
                        else voiceEngine.startListening()
                    },
                    modifier = Modifier
                        .size(40.dp)
                        .clip(CircleShape)
                        .background(if (voiceState == VoiceState.LISTENING) Color(0xFFEF4444) else FridayCard),
                ) {
                    Icon(
                        imageVector = if (voiceState == VoiceState.LISTENING) Icons.Default.Stop else Icons.Default.Mic,
                        contentDescription = "Voice",
                        tint = Color.White,
                    )
                }
                Spacer(Modifier.width(4.dp))
                IconButton(
                    onClick = {
                        val txt = inputText
                        inputText = ""
                        sendCommand(txt)
                    },
                    modifier = Modifier
                        .size(40.dp)
                        .clip(CircleShape)
                        .background(FridayCyan),
                ) {
                    Icon(Icons.Default.Send, contentDescription = "Send", tint = FridayBg)
                }
            }
        }
    }

    // Confirmation dialog for sensitive Android device actions (calls, SMS)
    pendingConfirmation?.let { pending ->
        AlertDialog(
            onDismissRequest = { pendingConfirmation = null },
            title = { Text("Confirm Device Action") },
            text = { Text(pending.description) },
            confirmButton = {
                Button(onClick = {
                    actionExecutor.execute(pending.action)
                    pendingConfirmation = null
                }) { Text("Allow") }
            },
            dismissButton = {
                TextButton(onClick = { pendingConfirmation = null }) { Text("Cancel") }
            },
        )
    }

    // Vault & Server Settings Sheet
    if (vaultOpen) {
        ModalBottomSheet(onDismissRequest = { vaultOpen = false }, containerColor = FridayPanel) {
            var serverInput by remember { mutableStateOf(session.serverUrl) }
            var usernameInput by remember { mutableStateOf("") }
            var passwordInput by remember { mutableStateOf("") }
            var statusMsg by remember { mutableStateOf("") }

            Column(modifier = Modifier.padding(18.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    listOf("tasks" to "Tasks", "notes" to "Notes", "memory" to "Memory", "settings" to "Sync").forEach { (id, label) ->
                        FilterChip(selected = vaultTab == id, onClick = { vaultTab = id }, label = { Text(label) })
                    }
                }

                when (vaultTab) {
                    "tasks" -> tasks.forEach { task ->
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            IconButton(onClick = {
                                scope.launch {
                                    api.toggleTask(task.id, !task.completed)
                                    tasks = api.fetchTasks()
                                }
                            }) {
                                Icon(
                                    imageVector = if (task.completed) Icons.Default.CheckCircle else Icons.Default.RadioButtonUnchecked,
                                    contentDescription = null,
                                    tint = if (task.completed) Color(0xFF4ADE80) else FridayMuted,
                                )
                            }
                            Text(task.task, color = FridayText, fontSize = 14.sp)
                        }
                    }

                    "notes" -> notes.forEach { note ->
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(10.dp))
                                .background(FridayCard)
                                .padding(10.dp),
                        ) {
                            Text(note.title, color = FridayCyan, fontWeight = FontWeight.SemiBold, fontSize = 13.sp)
                            Text(note.content, color = FridayText, fontSize = 13.sp)
                        }
                    }

                    "memory" -> memories.forEach { mem ->
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(10.dp))
                                .background(FridayPurple.copy(alpha = 0.14f))
                                .padding(10.dp),
                        ) {
                            Text(mem.category.uppercase(), color = FridayPurple, fontSize = 10.sp)
                            Text(mem.fact, color = FridayText, fontSize = 13.sp)
                        }
                    }

                    "settings" -> {
                        OutlinedTextField(
                            value = serverInput,
                            onValueChange = { serverInput = it },
                            label = { Text("Backend URL") },
                            modifier = Modifier.fillMaxWidth(),
                        )
                        Button(onClick = {
                            session.serverUrl = serverInput
                            scope.launch { models = api.fetchModels() }
                            statusMsg = "Saved server URL"
                        }) { Text("Save Server") }

                        OutlinedTextField(
                            value = usernameInput,
                            onValueChange = { usernameInput = it },
                            label = { Text("Username") },
                            modifier = Modifier.fillMaxWidth(),
                        )
                        OutlinedTextField(
                            value = passwordInput,
                            onValueChange = { passwordInput = it },
                            label = { Text("Password") },
                            visualTransformation = PasswordVisualTransformation(),
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth(),
                        )
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            Button(onClick = {
                                scope.launch {
                                    api.authenticate("login", usernameInput, passwordInput)
                                        .onSuccess {
                                            session.jwtToken = it.token
                                            statusMsg = "Signed in as ${it.user?.username}"
                                            refreshVault()
                                        }
                                        .onFailure { statusMsg = it.message ?: "Login error" }
                                }
                            }) { Text("Sign In") }
                            TextButton(onClick = {
                                scope.launch {
                                    api.authenticate("register", usernameInput, passwordInput)
                                        .onSuccess {
                                            session.jwtToken = it.token
                                            statusMsg = "Registered ${it.user?.username}"
                                            refreshVault()
                                        }
                                        .onFailure { statusMsg = it.message ?: "Register error" }
                                }
                            }) { Text("Register") }
                        }
                        if (statusMsg.isNotEmpty()) Text(statusMsg, color = FridayCyan, fontSize = 12.sp)
                    }
                }
                Spacer(Modifier.height(16.dp))
            }
        }
    }
}
