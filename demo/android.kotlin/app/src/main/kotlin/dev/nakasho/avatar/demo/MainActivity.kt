package dev.nakasho.avatar.demo

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.width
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
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.ViewModel
import android.graphics.Color as AndroidColor

private val Ink = Color(0xFF17110C)
private val ButtonWhite = Color(0xFFFFFDF8)
private val Orange = Color(0xFFF28A30)

/** 画面の回転で作り直されても、動きとカメラの向きを残す。 */
class AvatarViewModel : ViewModel() {
    val player = MotionPlayer()
    val orbit = Orbit()
}

class MainActivity : ComponentActivity() {
    private val model: AvatarViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // 端末がダークモードでも明るい見た目のまま。バーのアイコンは暗い色
        val bars = SystemBarStyle.light(AndroidColor.TRANSPARENT, AndroidColor.TRANSPARENT)
        enableEdgeToEdge(statusBarStyle = bars, navigationBarStyle = bars)
        setContent {
            MaterialTheme(colorScheme = lightColorScheme(surface = Paper, onSurface = Ink)) {
                Surface { AvatarScreen(model.player, model.orbit) }
            }
        }
    }
}

@Composable
private fun AvatarScreen(player: MotionPlayer, orbit: Orbit) {
    BoxWithConstraints(Modifier.fillMaxSize().background(Paper).safeDrawingPadding()) {
        if (maxWidth > maxHeight) {
            Row {
                Stage(player, orbit, Modifier.weight(1f).fillMaxHeight())
                Box(Modifier.width(320.dp).fillMaxHeight().verticalScroll(rememberScrollState())) {
                    MotionButtons(player)
                }
            }
        } else {
            Column {
                Stage(player, orbit, Modifier.weight(1f).fillMaxWidth())
                MotionButtons(player)
            }
        }
    }
}

@Composable
private fun Stage(player: MotionPlayer, orbit: Orbit, modifier: Modifier) {
    Column(modifier) {
        Column(Modifier.padding(start = 16.dp, top = 8.dp)) {
            Text("卒業帽のねずみ", fontSize = 20.sp, fontWeight = FontWeight.Bold)
            Text("Kotlin + Filament", fontSize = 13.sp)
        }
        AvatarView(player, orbit, Modifier.weight(1f).fillMaxWidth())
    }
}

@Composable
private fun MotionButtons(player: MotionPlayer) {
    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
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
