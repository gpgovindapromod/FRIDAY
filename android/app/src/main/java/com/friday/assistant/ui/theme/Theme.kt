package com.friday.assistant.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

val FridayCyan = Color(0xFF22D3EE)
val FridayPurple = Color(0xFFA855F7)
val FridayBg = Color(0xFF0C0D1A)
val FridayPanel = Color(0xFF14162A)
val FridayCard = Color(0xFF1D2038)
val FridayText = Color(0xFFF8FAFC)
val FridayMuted = Color(0xFF94A3B8)

private val DarkScheme = darkColorScheme(
    primary = FridayCyan,
    secondary = FridayPurple,
    background = FridayBg,
    surface = FridayPanel,
    surfaceVariant = FridayCard,
    onPrimary = FridayBg,
    onBackground = FridayText,
    onSurface = FridayText,
)

@Composable
fun FridayTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = DarkScheme,
        content = content,
    )
}
