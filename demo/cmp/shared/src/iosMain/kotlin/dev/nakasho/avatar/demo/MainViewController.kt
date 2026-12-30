package dev.nakasho.avatar.demo

import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.ExperimentalComposeUiApi
import androidx.compose.ui.window.ComposeUIViewController
import platform.UIKit.UIViewController

/** Swift のアプリが呼ぶ入口。[makeAvatar] は 3D 表示を作る。 */
@OptIn(ExperimentalComposeUiApi::class)
fun MainViewController(makeAvatar: () -> NativeAvatar): UIViewController =
    ComposeUIViewController(
        // 最初の絵が出るまでの下地は白。透明にして、Swift 側の紙の色を見せる
        configure = { opaque = false },
    ) {
        CompositionLocalProvider(LocalNativeAvatarFactory provides makeAvatar) { App() }
    }
