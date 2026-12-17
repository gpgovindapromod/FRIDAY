package com.friday.assistant.ui.components

import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.unit.dp
import com.friday.assistant.ui.theme.FridayCyan
import com.friday.assistant.ui.theme.FridayPurple
import com.friday.assistant.voice.VoiceState
import kotlin.math.PI
import kotlin.math.sin

@Composable
fun VoiceOrbCanvas(
    state: VoiceState,
    rmsLevel: Float,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val transition = rememberInfiniteTransition(label = "orb")
    val phase by transition.animateFloat(
        initialValue = 0f,
        targetValue = (2 * PI).toFloat(),
        animationSpec = infiniteRepeatable(
            animation = tween(
                durationMillis = when (state) {
                    VoiceState.LISTENING -> 900
                    VoiceState.PROCESSING -> 700
                    VoiceState.SPEAKING -> 1100
                    VoiceState.IDLE -> 2800
                },
                easing = LinearEasing,
            ),
            repeatMode = RepeatMode.Restart,
        ),
        label = "phase",
    )

    val pulse by transition.animateFloat(
        initialValue = 0.96f,
        targetValue = 1.04f,
        animationSpec = infiniteRepeatable(
            animation = tween(1600),
            repeatMode = RepeatMode.Reverse,
        ),
        label = "pulse",
    )

    Box(
        modifier = modifier
            .size(210.dp)
            .clickable(
                interactionSource = remember { MutableInteractionSource() },
                indication = null,
                onClick = onClick,
            ),
        contentAlignment = Alignment.Center,
    ) {
        Canvas(modifier = Modifier.size(210.dp)) {
            val center = Offset(size.width / 2f, size.height / 2f)
            val baseRadius = size.minDimension * 0.34f
            val boost = if (state == VoiceState.LISTENING) rmsLevel * 18f else 0f
            val radius = baseRadius * pulse + boost

            val accent = if (state == VoiceState.PROCESSING) FridayPurple else FridayCyan

            // Outer ambient glow
            drawCircle(
                brush = Brush.radialGradient(
                    colors = listOf(
                        accent.copy(alpha = 0.35f),
                        FridayPurple.copy(alpha = 0.14f),
                        Color.Transparent,
                    ),
                    center = center,
                    radius = radius * 1.45f,
                ),
                radius = radius * 1.45f,
                center = center,
            )

            // Main orb body
            drawCircle(
                brush = Brush.radialGradient(
                    colors = listOf(
                        Color(0xFF161A30),
                        accent.copy(alpha = 0.25f),
                        accent.copy(alpha = 0.55f),
                    ),
                    center = center,
                    radius = radius,
                ),
                radius = radius,
                center = center,
            )

            // Ring border
            drawCircle(
                color = accent.copy(alpha = 0.75f),
                radius = radius,
                center = center,
                style = Stroke(width = 3f),
            )

            // Acoustic ribbon waves
            val amp = when (state) {
                VoiceState.IDLE -> 7f
                VoiceState.LISTENING -> 14f + rmsLevel * 22f
                VoiceState.PROCESSING -> 18f
                VoiceState.SPEAKING -> 20f
            }

            for (layer in 0..1) {
                val path = Path()
                val layerColor = if (layer == 0) FridayCyan else FridayPurple
                val freq = if (layer == 0) 2.2f else 3.0f
                val step = 6f
                var x = 0f
                while (x <= size.width) {
                    val norm = x / size.width
                    val envelope = sin(norm * PI).toFloat()
                    val y = center.y + sin(norm * freq * PI * 2f + phase + layer * 1.1f).toFloat() * amp * envelope
                    if (x == 0f) path.moveTo(x, y) else path.lineTo(x, y)
                    x += step
                }
                drawPath(
                    path = path,
                    color = layerColor.copy(alpha = 0.85f),
                    style = Stroke(width = if (layer == 0) 3.5f else 2.5f),
                )
            }
        }
    }
}
