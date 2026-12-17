package com.friday.assistant

import android.Manifest
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import com.friday.assistant.actions.DeviceActionExecutor
import com.friday.assistant.data.api.FridayApiClient
import com.friday.assistant.data.local.SessionStore
import com.friday.assistant.ui.screens.CockpitScreen
import com.friday.assistant.ui.theme.FridayTheme
import com.friday.assistant.voice.VoiceEngine

class MainActivity : ComponentActivity() {
    private lateinit var voiceEngine: VoiceEngine

    private val permissionLauncher = registerForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) { }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val perms = mutableListOf(Manifest.permission.RECORD_AUDIO)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            perms.add(Manifest.permission.POST_NOTIFICATIONS)
        }
        permissionLauncher.launch(perms.toTypedArray())

        val session = SessionStore(applicationContext)
        val api = FridayApiClient(session)
        val actionExecutor = DeviceActionExecutor(applicationContext)

        var submitHook: ((String) -> Unit)? = null
        voiceEngine = VoiceEngine(applicationContext) { transcript ->
            submitHook?.invoke(transcript)
        }

        setContent {
            FridayTheme {
                CockpitScreen(
                    session = session,
                    api = api,
                    voiceEngine = voiceEngine,
                    actionExecutor = actionExecutor,
                    onBindVoiceSubmit = { cb -> submitHook = cb },
                )
            }
        }
    }

    override fun onDestroy() {
        voiceEngine.release()
        super.onDestroy()
    }
}
