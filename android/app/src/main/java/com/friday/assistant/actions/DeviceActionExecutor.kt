package com.friday.assistant.actions

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.provider.AlarmClock
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.booleanOrNull
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.intOrNull
import kotlinx.serialization.json.jsonPrimitive

data class PendingConfirmation(
    val description: String,
    val action: JsonObject,
)

class DeviceActionExecutor(private val context: Context) {

    fun needsConfirmation(action: JsonObject): Boolean {
        val explicit = action["requires_confirmation"]?.jsonPrimitive?.booleanOrNull == true
        val type = action["type"]?.jsonPrimitive?.contentOrNull.orEmpty()
        return explicit || type == "android_dial_call" || type == "android_send_sms"
    }

    fun describe(action: JsonObject): String {
        val type = action["type"]?.jsonPrimitive?.contentOrNull.orEmpty()
        return when (type) {
            "android_dial_call" -> "Open phone dialer for ${action["phone"]?.jsonPrimitive?.contentOrNull ?: "contact"}?"
            "android_send_sms" -> "Compose SMS to ${action["phone"]?.jsonPrimitive?.contentOrNull ?: "contact"}?"
            else -> "Allow FRIDAY to run $type?"
        }
    }

    fun execute(action: JsonObject): String? {
        val type = action["type"]?.jsonPrimitive?.contentOrNull ?: return null
        val intent: Intent? = when (type) {
            "open_url" -> {
                val url = action["url"]?.jsonPrimitive?.contentOrNull ?: return null
                val parsed = Uri.parse(url)
                val scheme = parsed.scheme?.lowercase()
                if (scheme != "http" && scheme != "https") return "Blocked unsafe URL scheme"
                Intent(Intent.ACTION_VIEW, parsed)
            }

            "android_set_alarm" -> {
                val hour = action["hour"]?.jsonPrimitive?.intOrNull ?: 7
                val minute = action["minute"]?.jsonPrimitive?.intOrNull ?: 0
                val label = action["label"]?.jsonPrimitive?.contentOrNull ?: "FRIDAY Alarm"
                Intent(AlarmClock.ACTION_SET_ALARM).apply {
                    putExtra(AlarmClock.EXTRA_HOUR, hour)
                    putExtra(AlarmClock.EXTRA_MINUTES, minute)
                    putExtra(AlarmClock.EXTRA_MESSAGE, label)
                    putExtra(AlarmClock.EXTRA_SKIP_UI, false)
                }
            }

            "android_dial_call" -> {
                val phone = action["phone"]?.jsonPrimitive?.contentOrNull ?: return null
                Intent(Intent.ACTION_DIAL, Uri.parse("tel:$phone"))
            }

            "android_send_sms" -> {
                val phone = action["phone"]?.jsonPrimitive?.contentOrNull.orEmpty()
                val body = action["message"]?.jsonPrimitive?.contentOrNull.orEmpty()
                Intent(Intent.ACTION_SENDTO, Uri.parse("smsto:$phone")).apply {
                    putExtra("sms_body", body)
                }
            }

            "android_share_text" -> {
                val text = action["text"]?.jsonPrimitive?.contentOrNull ?: return null
                Intent.createChooser(
                    Intent(Intent.ACTION_SEND).apply {
                        this.type = "text/plain"
                        putExtra(Intent.EXTRA_TEXT, text)
                    },
                    "Share from FRIDAY",
                )
            }

            "android_open_app" -> {
                val pkg = action["package_or_name"]?.jsonPrimitive?.contentOrNull ?: return null
                context.packageManager.getLaunchIntentForPackage(pkg)
            }

            else -> null
        }

        return if (intent != null) {
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            runCatching { context.startActivity(intent) }.exceptionOrNull()?.message
        } else {
            null
        }
    }
}
