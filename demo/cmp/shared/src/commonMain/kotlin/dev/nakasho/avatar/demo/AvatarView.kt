package dev.nakasho.avatar.demo

import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color

/** 背景の紙の色。 */
val Paper = Color(0xFFDFB97F)

/** 3D を描いている部品の名前。 */
expect val rendererName: String

/**
 * ねずみの 3D 表示。Android は Filament、iOS は RealityKit で描く。
 * [play] が変わると動きを切りかえ、1 回だけの動きが終わると [onFinished] を 1 度呼ぶ。
 */
@Composable
expect fun AvatarView(
    play: MotionPlayer.Play,
    onFinished: (MotionPlayer.Play) -> Unit,
    modifier: Modifier = Modifier,
)
