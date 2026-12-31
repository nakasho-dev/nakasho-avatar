package dev.nakasho.avatar.demo

import androidx.compose.ui.ExperimentalComposeUiApi
import androidx.compose.ui.window.ComposeUIViewController
import platform.UIKit.UIViewController

/** Swift のアプリが呼ぶ入口。 */
@OptIn(ExperimentalComposeUiApi::class)
fun MainViewController(): UIViewController =
    // 最初の絵が出るまでの下地は白。透明にして、Swift 側の紙の色を見せる
    ComposeUIViewController(configure = { opaque = false }) { App() }
