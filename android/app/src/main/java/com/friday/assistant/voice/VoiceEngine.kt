package com.friday.assistant.voice

import android.Manifest
import android.annotation.SuppressLint
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaPlayer
import android.media.MediaRecorder
import android.media.audiofx.AcousticEchoCanceler
import android.media.audiofx.NoiseSuppressor
import android.os.Build
import android.os.Bundle
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import androidx.core.content.ContextCompat
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import java.io.ByteArrayOutputStream
import java.io.File
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.ArrayDeque
import java.util.Locale
import java.util.concurrent.atomic.AtomicBoolean
import kotlin.math.sqrt

enum class VoiceState {
    IDLE,
    LISTENING,
    PROCESSING,
    SPEAKING,
}

class VoiceEngine(
    private val context: Context,
    private val onFinalTranscript: (String) -> Unit,
) : TextToSpeech.OnInitListener {

    private val _state = MutableStateFlow(VoiceState.IDLE)
    val state: StateFlow<VoiceState> = _state

    private val _transcript = MutableStateFlow("Tap the orb to speak")
    val transcript: StateFlow<String> = _transcript

    private val _rmsLevel = MutableStateFlow(0f)
    val rmsLevel: StateFlow<Float> = _rmsLevel

    private var tts: TextToSpeech? = TextToSpeech(context, this)
    private var ttsReady = false
    private var recognizer: SpeechRecognizer? = null
    private var mediaPlayer: MediaPlayer? = null
    private var audioRecorder: MediaRecorder? = null
    private var recordingFile: File? = null
    private var isRecordingFallback = false
    private var lastPartialText = ""
    private var onRecordedAudioFallback: ((ByteArray) -> Unit)? = null
    private val audioQueue = ArrayDeque<Pair<ByteArray, String>>()
    private var isPlayingQueuedAudio = false
    private val duplexRunning = AtomicBoolean(false)
    private var duplexThread: Thread? = null
    private var duplexRecord: AudioRecord? = null
    private var echoCanceler: AcousticEchoCanceler? = null
    private var noiseSuppressor: NoiseSuppressor? = null

    fun setRecordedAudioHandler(handler: (ByteArray) -> Unit) {
        onRecordedAudioFallback = handler
    }

    fun setListening(label: String? = null) {
        _state.value = VoiceState.LISTENING
        if (label != null) _transcript.value = label
    }

    override fun onInit(status: Int) {
        if (status == TextToSpeech.SUCCESS) {
            val ukResult = tts?.setLanguage(Locale.UK)
            if (ukResult == TextToSpeech.LANG_MISSING_DATA || ukResult == TextToSpeech.LANG_NOT_SUPPORTED) {
                tts?.language = Locale.US
            }
            tts?.setSpeechRate(1.0f)
            tts?.setPitch(0.96f)
            tts?.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
                override fun onStart(utteranceId: String?) {
                    _state.value = VoiceState.SPEAKING
                }

                override fun onDone(utteranceId: String?) {
                    if (_state.value == VoiceState.SPEAKING) _state.value = VoiceState.IDLE
                }

                @Deprecated("Deprecated in Java")
                override fun onError(utteranceId: String?) {
                    if (_state.value == VoiceState.SPEAKING) _state.value = VoiceState.IDLE
                }
            })
            ttsReady = true
        }
    }

    fun setProcessing(label: String? = null) {
        _state.value = VoiceState.PROCESSING
        if (label != null) _transcript.value = label
    }

    fun setIdle() {
        _state.value = VoiceState.IDLE
        _rmsLevel.value = 0f
    }

    fun enqueueAudioBytes(audioBytes: ByteArray, mimeType: String = "audio/wav") {
        synchronized(audioQueue) {
            audioQueue.addLast(audioBytes to mimeType)
            if (!isPlayingQueuedAudio) {
                playNextQueuedAudioLocked()
            }
        }
    }

    private fun playNextQueuedAudioLocked() {
        val next = audioQueue.removeFirstOrNull()
        if (next == null) {
            isPlayingQueuedAudio = false
            _state.value = if (duplexRunning.get()) VoiceState.LISTENING else VoiceState.IDLE
            return
        }
        isPlayingQueuedAudio = true
        val (bytes, mime) = next
        val ext = if (mime.contains("wav")) ".wav" else ".mp3"
        val ok = runCatching {
            val tmpFile = File.createTempFile("friday_tts_", ext, context.cacheDir)
            tmpFile.writeBytes(bytes)
            releasePlayer()
            mediaPlayer = MediaPlayer().apply {
                setDataSource(tmpFile.absolutePath)
                setOnPreparedListener {
                    _state.value = VoiceState.SPEAKING
                    start()
                }
                setOnCompletionListener {
                    tmpFile.delete()
                    releasePlayer()
                    synchronized(audioQueue) { playNextQueuedAudioLocked() }
                }
                setOnErrorListener { _, _, _ ->
                    tmpFile.delete()
                    releasePlayer()
                    synchronized(audioQueue) { playNextQueuedAudioLocked() }
                    true
                }
                prepareAsync()
            }
        }.isSuccess
        if (!ok) {
            synchronized(audioQueue) { playNextQueuedAudioLocked() }
        }
    }

    fun playAudioBytes(audioBytes: ByteArray, mimeType: String = "audio/wav"): Boolean {
        stopSpeaking()
        enqueueAudioBytes(audioBytes, mimeType)
        return true
    }

    fun speak(text: String) {
        if (!ttsReady || text.isBlank()) {
            setIdle()
            return
        }
        val clean = text
            .replace(Regex("```[\\s\\S]*?```"), " Code block omitted. ")
            .replace(Regex("\\|[-:\\s|]+\\|"), " ")
            .replace("|", ", ")
            .replace(Regex("\\[([^\\]]+)\\]\\([^)]+\\)"), "$1")
            .replace(Regex("https?://\\S+"), "")
            .replace(Regex("[*_`#>]"), "")
            .replace(Regex("\\s+"), " ")
            .trim()
        if (clean.isEmpty()) {
            setIdle()
            return
        }
        tts?.speak(clean, TextToSpeech.QUEUE_FLUSH, null, "friday_reply_${System.currentTimeMillis()}")
    }

    private fun releasePlayer() {
        mediaPlayer?.release()
        mediaPlayer = null
    }

    fun stopSpeaking() {
        synchronized(audioQueue) {
            audioQueue.clear()
            isPlayingQueuedAudio = false
        }
        runCatching { mediaPlayer?.stop() }
        releasePlayer()
        tts?.stop()
        if (_state.value == VoiceState.SPEAKING) {
            _state.value = if (duplexRunning.get()) VoiceState.LISTENING else VoiceState.IDLE
        }
    }

    private fun pcm16ToWav(pcmBytes: ByteArray, sampleRate: Int = 16000): ByteArray {
        val header = ByteBuffer.allocate(44).order(ByteOrder.LITTLE_ENDIAN).apply {
            put("RIFF".toByteArray())
            putInt(36 + pcmBytes.size)
            put("WAVE".toByteArray())
            put("fmt ".toByteArray())
            putInt(16)
            putShort(1)
            putShort(1)
            putInt(sampleRate)
            putInt(sampleRate * 2)
            putShort(2)
            putShort(16)
            put("data".toByteArray())
            putInt(pcmBytes.size)
        }.array()
        return header + pcmBytes
    }

    @SuppressLint("MissingPermission")
    fun startDuplexMode(
        onBargeIn: () -> Unit,
        onUtterance: (ByteArray) -> Unit,
    ): Boolean {
        if (!hasRecordPermission()) {
            _transcript.value = "Microphone permission required"
            return false
        }
        if (duplexRunning.getAndSet(true)) return true

        val sampleRate = 16000
        val minBuf = AudioRecord.getMinBufferSize(
            sampleRate,
            AudioFormat.CHANNEL_IN_MONO,
            AudioFormat.ENCODING_PCM_16BIT,
        ).coerceAtLeast(3200)

        val record = AudioRecord(
            MediaRecorder.AudioSource.VOICE_COMMUNICATION,
            sampleRate,
            AudioFormat.CHANNEL_IN_MONO,
            AudioFormat.ENCODING_PCM_16BIT,
            minBuf * 2,
        )
        if (record.state != AudioRecord.STATE_INITIALIZED) {
            record.release()
            duplexRunning.set(false)
            _transcript.value = "Could not initialize duplex microphone"
            return false
        }

        if (AcousticEchoCanceler.isAvailable()) {
            echoCanceler = AcousticEchoCanceler.create(record.audioSessionId)?.apply { enabled = true }
        }
        if (NoiseSuppressor.isAvailable()) {
            noiseSuppressor = NoiseSuppressor.create(record.audioSessionId)?.apply { enabled = true }
        }

        duplexRecord = record
        _state.value = VoiceState.LISTENING
        _transcript.value = "Live Duplex active — speak freely"

        duplexThread = Thread {
            val frameShorts = ShortArray(320) // 20ms @ 16kHz
            val preRoll = ArrayDeque<ByteArray>()
            val preRollMaxFrames = 20 // ~400ms
            val speechStream = ByteArrayOutputStream()
            var inSpeech = false
            var speechStartMs = 0L
            var lastVoiceMs = 0L
            var bargeFrames = 0
            var noiseFloor = 0.008

            record.startRecording()
            try {
                while (duplexRunning.get()) {
                    val read = record.read(frameShorts, 0, frameShorts.size)
                    if (read <= 0) continue

                    var sumSq = 0.0
                    val pcmBytes = ByteArray(read * 2)
                    for (i in 0 until read) {
                        val s = frameShorts[i]
                        val norm = s / 32768.0
                        sumSq += norm * norm
                        pcmBytes[i * 2] = (s.toInt() and 0xFF).toByte()
                        pcmBytes[i * 2 + 1] = ((s.toInt() shr 8) and 0xFF).toByte()
                    }
                    val rms = sqrt(sumSq / read)
                    if (_state.value != VoiceState.SPEAKING) {
                        _rmsLevel.value = (rms * 8.0).toFloat().coerceIn(0f, 1f)
                    }

                    val now = System.currentTimeMillis()
                    if (!inSpeech) {
                        preRoll.addLast(pcmBytes)
                        while (preRoll.size > preRollMaxFrames) preRoll.removeFirst()

                        if (_state.value == VoiceState.SPEAKING) {
                            val bargeThresh = maxOf(0.068, noiseFloor * 4.5)
                            if (rms >= bargeThresh) {
                                bargeFrames++
                                if (bargeFrames >= 6) { // ~120ms sustained barge-in
                                    bargeFrames = 0
                                    inSpeech = true
                                    speechStartMs = now
                                    lastVoiceMs = now
                                    speechStream.reset()
                                    for (pf in preRoll) speechStream.write(pf)
                                    preRoll.clear()
                                    onBargeIn()
                                }
                            } else {
                                bargeFrames = 0
                            }
                            continue
                        }

                        val startThresh = maxOf(0.016, noiseFloor * 2.5)
                        if (rms >= startThresh) {
                            inSpeech = true
                            speechStartMs = now
                            lastVoiceMs = now
                            speechStream.reset()
                            for (pf in preRoll) speechStream.write(pf)
                            preRoll.clear()
                            _state.value = VoiceState.LISTENING
                            _transcript.value = "Hearing you..."
                        } else {
                            noiseFloor = (noiseFloor * 0.96 + rms * 0.04).coerceIn(0.004, 0.022)
                        }
                    } else {
                        speechStream.write(pcmBytes)
                        val continueThresh = maxOf(0.012, noiseFloor * 1.9)
                        if (rms >= continueThresh) {
                            lastVoiceMs = now
                        }
                        val silenceMs = now - lastVoiceMs
                        val elapsedMs = now - speechStartMs
                        if ((silenceMs >= 680 && elapsedMs >= 320) || elapsedMs >= 15000) {
                            inSpeech = false
                            val rawPcm = speechStream.toByteArray()
                            speechStream.reset()
                            if (rawPcm.size > 6400) {
                                _state.value = VoiceState.PROCESSING
                                _transcript.value = "Transcribing..."
                                onUtterance(pcm16ToWav(rawPcm, sampleRate))
                            }
                        }
                    }
                }
            } finally {
                runCatching { record.stop() }
                runCatching { record.release() }
                runCatching { echoCanceler?.release() }
                runCatching { noiseSuppressor?.release() }
                echoCanceler = null
                noiseSuppressor = null
                duplexRecord = null
            }
        }.apply {
            name = "FridayDuplexAudio"
            isDaemon = true
            start()
        }
        return true
    }

    fun stopDuplexMode() {
        if (!duplexRunning.getAndSet(false)) return
        runCatching { duplexThread?.join(400) }
        duplexThread = null
        _rmsLevel.value = 0f
        if (_state.value != VoiceState.SPEAKING) {
            setIdle()
        }
    }

    private fun hasRecordPermission(): Boolean =
        ContextCompat.checkSelfPermission(context, Manifest.permission.RECORD_AUDIO) ==
            PackageManager.PERMISSION_GRANTED

    private fun startWhisperRecorderFallback() {
        val outFile = File.createTempFile("friday_rec_", ".m4a", context.cacheDir)
        recordingFile = outFile
        val recorder = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            MediaRecorder(context)
        } else {
            @Suppress("DEPRECATION")
            MediaRecorder()
        }
        runCatching {
            recorder.setAudioSource(MediaRecorder.AudioSource.MIC)
            recorder.setOutputFormat(MediaRecorder.OutputFormat.MPEG_4)
            recorder.setAudioEncoder(MediaRecorder.AudioEncoder.AAC)
            recorder.setAudioSamplingRate(16000)
            recorder.setAudioEncodingBitRate(64000)
            recorder.setOutputFile(outFile.absolutePath)
            recorder.prepare()
            recorder.start()
            audioRecorder = recorder
            isRecordingFallback = true
            _state.value = VoiceState.LISTENING
            _transcript.value = "Recording... tap orb when done"
        }.onFailure {
            runCatching { recorder.release() }
            outFile.delete()
            isRecordingFallback = false
            _transcript.value = "Microphone unavailable: ${it.message}"
            setIdle()
        }
    }

    private fun stopWhisperRecorderFallback() {
        isRecordingFallback = false
        val rec = audioRecorder
        audioRecorder = null
        val file = recordingFile
        recordingFile = null
        runCatching {
            rec?.stop()
            rec?.release()
        }
        if (file != null && file.exists() && file.length() > 1000) {
            val bytes = file.readBytes()
            file.delete()
            setProcessing("Transcribing...")
            onRecordedAudioFallback?.invoke(bytes)
        } else {
            file?.delete()
            _transcript.value = "Recording too short — please try again"
            setIdle()
        }
    }

    fun startListening() {
        stopSpeaking()
        if (!hasRecordPermission()) {
            _transcript.value = "Microphone permission required"
            setIdle()
            return
        }

        if (!SpeechRecognizer.isRecognitionAvailable(context)) {
            startWhisperRecorderFallback()
            return
        }

        lastPartialText = ""
        recognizer?.destroy()
        recognizer = SpeechRecognizer.createSpeechRecognizer(context).apply {
            setRecognitionListener(object : RecognitionListener {
                override fun onReadyForSpeech(params: Bundle?) {
                    _state.value = VoiceState.LISTENING
                    _transcript.value = "Listening..."
                }

                override fun onBeginningOfSpeech() {}

                override fun onRmsChanged(rmsdB: Float) {
                    val normalized = ((rmsdB + 2f) / 12f).coerceIn(0f, 1f)
                    _rmsLevel.value = normalized
                }

                override fun onBufferReceived(buffer: ByteArray?) {}

                override fun onEndOfSpeech() {
                    _rmsLevel.value = 0f
                }

                override fun onError(error: Int) {
                    _rmsLevel.value = 0f
                    if (lastPartialText.isNotBlank()) {
                        val text = lastPartialText.trim()
                        lastPartialText = ""
                        _transcript.value = text
                        onFinalTranscript(text)
                        return
                    }
                    if (error == SpeechRecognizer.ERROR_NETWORK || error == SpeechRecognizer.ERROR_SERVER || error == SpeechRecognizer.ERROR_CLIENT) {
                        startWhisperRecorderFallback()
                        return
                    }
                    _transcript.value = when (error) {
                        SpeechRecognizer.ERROR_NO_MATCH, SpeechRecognizer.ERROR_SPEECH_TIMEOUT ->
                            "Didn't catch that — tap orb to try again"
                        SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS ->
                            "Microphone permission required"
                        SpeechRecognizer.ERROR_AUDIO ->
                            "Audio capture error"
                        else -> "Speech recognition error ($error)"
                    }
                    if (_state.value == VoiceState.LISTENING) setIdle()
                }

                override fun onResults(results: Bundle?) {
                    val matches = results?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
                    val text = (matches?.firstOrNull() ?: lastPartialText).trim()
                    lastPartialText = ""
                    if (text.isNotEmpty()) {
                        _transcript.value = text
                        onFinalTranscript(text)
                    } else {
                        _transcript.value = "Didn't catch that — tap orb to try again"
                        setIdle()
                    }
                }

                override fun onPartialResults(partialResults: Bundle?) {
                    val matches = partialResults?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
                    val partial = matches?.firstOrNull().orEmpty()
                    if (partial.isNotEmpty()) {
                        lastPartialText = partial
                        _transcript.value = partial
                    }
                }

                override fun onEvent(eventType: Int, params: Bundle?) {}
            })
        }

        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true)
            putExtra(RecognizerIntent.EXTRA_LANGUAGE, Locale.getDefault())
        }
        recognizer?.startListening(intent)
    }

    fun stopListening() {
        if (isRecordingFallback) {
            stopWhisperRecorderFallback()
            return
        }
        recognizer?.stopListening()
        _rmsLevel.value = 0f
        if (_state.value == VoiceState.LISTENING) {
            if (lastPartialText.isNotBlank()) {
                val text = lastPartialText.trim()
                lastPartialText = ""
                _transcript.value = text
                onFinalTranscript(text)
            } else {
                _state.value = VoiceState.IDLE
            }
        }
    }

    fun release() {
        stopDuplexMode()
        runCatching { audioRecorder?.release() }
        recordingFile?.delete()
        releasePlayer()
        recognizer?.destroy()
        tts?.shutdown()
    }
}
