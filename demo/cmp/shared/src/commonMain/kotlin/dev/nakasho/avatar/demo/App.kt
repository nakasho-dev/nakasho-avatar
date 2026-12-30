package dev.nakasho.avatar.demo

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.TextAutoSize
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.Layout
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

private val Ink = Color(0xFF17110C)
private val ButtonWhite = Color(0xFFFFFDF8)
private val Orange = Color(0xFFF28A30)

@Composable
fun App() {
    val player = remember { MotionPlayer() }
    MaterialTheme(colorScheme = lightColorScheme(surface = Paper, onSurface = Ink)) {
        Surface {
            AvatarLayout(
                stage = { Stage(player) },
                buttons = { MotionButtons(player) },
                modifier = Modifier.fillMaxSize().safeDrawingPadding(),
            )
        }
    }
}

/**
 * 縦長なら上下、横長なら左右に並べる。
 * Column と Row を if で分けると回転のたびに 3D を読み直すので、置く場所だけを変える。
 */
@Composable
private fun AvatarLayout(
    stage: @Composable () -> Unit,
    buttons: @Composable () -> Unit,
    modifier: Modifier,
) {
    Layout(contents = listOf(stage, buttons), modifier = modifier) { (stages, buttonGroups), constraints ->
        val width = constraints.maxWidth
        val height = constraints.maxHeight
        val isWide = width > height
        val buttonsPlaceable = buttonGroups.single().measure(
            if (isWide) {
                Constraints.fixed(320.dp.roundToPx().coerceAtMost(width), height)
            } else {
                Constraints(minWidth = width, maxWidth = width, maxHeight = height)
            },
        )
        val stagePlaceable = stages.single().measure(
            if (isWide) {
                Constraints.fixed(width - buttonsPlaceable.width, height)
            } else {
                Constraints.fixed(width, height - buttonsPlaceable.height)
            },
        )
        layout(width, height) {
            stagePlaceable.placeRelative(0, 0)
            buttonsPlaceable.placeRelative(width - buttonsPlaceable.width, height - buttonsPlaceable.height)
        }
    }
}

@Composable
private fun Stage(player: MotionPlayer) {
    Column {
        Column(Modifier.padding(start = 16.dp, top = 8.dp)) {
            Text("卒業帽のねずみ", fontSize = 20.sp, fontWeight = FontWeight.Bold)
            Text("Compose Multiplatform + $rendererName", fontSize = 13.sp)
        }
        AvatarView(player.play, player::finished, Modifier.weight(1f).fillMaxWidth())
    }
}

@Composable
private fun MotionButtons(player: MotionPlayer) {
    Column(
        Modifier.verticalScroll(rememberScrollState()).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Motion.entries.chunked(3).forEach { row ->
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                row.forEach { motion ->
                    MotionButton(
                        motion = motion,
                        playing = player.play.motion == motion,
                        enabled = motion != Motion.StandUp || player.isSitting,
                        onClick = { player.request(motion) },
                        modifier = Modifier.weight(1f),
                    )
                }
            }
        }
    }
}

@Composable
private fun MotionButton(
    motion: Motion,
    playing: Boolean,
    enabled: Boolean,
    onClick: () -> Unit,
    modifier: Modifier,
) {
    OutlinedButton(
        onClick = onClick,
        modifier = modifier.heightIn(min = 48.dp).semantics { selected = playing },
        enabled = enabled,
        shape = RoundedCornerShape(14.dp),
        colors = ButtonDefaults.outlinedButtonColors(
            containerColor = if (playing) Orange else ButtonWhite,
            contentColor = Ink,
            disabledContainerColor = ButtonWhite.copy(alpha = 0.5f),
            disabledContentColor = Ink.copy(alpha = 0.4f),
        ),
        border = BorderStroke(2.dp, if (enabled) Ink else Ink.copy(alpha = 0.4f)),
        contentPadding = PaddingValues(horizontal = 4.dp),
    ) {
        // 文字を大きくする設定でも 1 行に収める
        Text(
            motion.label,
            fontWeight = FontWeight.Bold,
            maxLines = 1,
            autoSize = TextAutoSize.StepBased(minFontSize = 10.sp, maxFontSize = 15.sp),
        )
    }
}
