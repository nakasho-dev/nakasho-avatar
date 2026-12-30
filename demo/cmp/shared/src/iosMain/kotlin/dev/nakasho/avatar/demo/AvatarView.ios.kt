package dev.nakasho.avatar.demo

import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Modifier
import androidx.compose.ui.viewinterop.UIKitInteropInteractionMode
import androidx.compose.ui.viewinterop.UIKitInteropProperties
import androidx.compose.ui.viewinterop.UIKitViewController
import platform.UIKit.UIViewController

/** RealityKit は Kotlin から呼べないので、3D 表示は Swift がこの形で作る。 */
interface NativeAvatar {
    val viewController: UIViewController

    /** [clip] は USDZ での動きの名前。[onFinished] は 1 回だけの動きの終わりに、メインスレッドで呼ぶ。 */
    fun play(clip: String, number: Int, onFinished: () -> Unit)
}

/** Swift から受け取った、[NativeAvatar] の作り方。 */
internal val LocalNativeAvatarFactory = staticCompositionLocalOf<() -> NativeAvatar> {
    error("MainViewController に makeAvatar を渡してください")
}

actual val rendererName = "RealityKit"

@Composable
actual fun AvatarView(
    play: MotionPlayer.Play,
    onFinished: (MotionPlayer.Play) -> Unit,
    modifier: Modifier,
) {
    val makeAvatar = LocalNativeAvatarFactory.current
    val avatar = remember { makeAvatar() }
    val currentOnFinished by rememberUpdatedState(onFinished)

    UIKitViewController(
        factory = { avatar.viewController },
        modifier = modifier,
        properties = UIKitInteropProperties(
            // 既定では Compose が指の動きを 0.15 秒調べてから渡すので、すぐ渡す設定にする
            interactionMode = UIKitInteropInteractionMode.NonCooperative,
            isNativeAccessibilityEnabled = true,
        ),
    )
    LaunchedEffect(play) {
        avatar.play(play.motion.name, play.number) { currentOnFinished(play) }
    }
}
