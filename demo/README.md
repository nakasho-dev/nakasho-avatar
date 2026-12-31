# デモアプリ

[卒業帽のねずみ](../README.md)を、自分のアプリの中で動かすための見本です。5つとも同じ画面で、ボタンで動きを選び、指でねずみを回せます。

<img src="../docs/demo.png" width="692" alt="デモの画面。縦長では上にねずみ、下に12個のボタン。横長では左にねずみ、右にボタン">

| フォルダ | 作り方 | 3D の表示 | 使うモデル |
|---|---|---|---|
| [android.kotlin](android.kotlin/README.md) | Kotlin、Jetpack Compose | Filament | GLB |
| [ios.swift](ios.swift/README.md) | Swift、SwiftUI | RealityKit | USDZ |
| [cmp](cmp/README.md) | Kotlin、Compose Multiplatform | Android は Filament、iOS は RealityKit | GLB と USDZ |
| [maui](maui/README.md) | C#、.NET MAUI | HybridWebView の中の three.js | GLB |
| [maui.evergine](maui.evergine/README.md) | C#、.NET MAUI | Evergine(Web ビューなし) | GLB |

対象は Android 12 以降と iOS 26 以降です。

## 操作

- ボタン: 動きを変える。前の動きから 0.28 秒かけてなめらかに移る
- 1本の指でなぞる: 回す
- 2本の指で広げる、つまむ: 大きくする、小さくする
- 2回続けてたたく: 見る向きと大きさを初めに戻す

「立ちあがる」は、すわっているときだけ押せます。すわっている間にほかの動きを選ぶと、立ちあがってから始まります。

## フォルダの約束

- モデルは [`models/`](../models)、three.js は [`viewer/three/`](../viewer/three) にあるものを、ビルドのときに取りこみます。デモのフォルダだけを別の場所に移すと、ビルドできません。
- [`common/shadow.glb`](common) は、足もとの影です。

## 確かめたこと

| フォルダ | ビルド | 画面で動かす |
|---|---|---|
| android.kotlin | した | Android 12 と 16 のエミュレーター |
| cmp | した | Android 12 と 16 のエミュレーター、iOS 26.5 のシミュレーター |
| maui | した(iOS は Xcode の版の確認を外して) | Android 12 と 16 のエミュレーター、iOS 26.5 のシミュレーター |
| maui.evergine | した | Android 16 のエミュレーター、iOS 26.5 のシミュレーター |
| ios.swift | した | iOS 26.5 のシミュレーター |

iOS は Xcode 27.3 と iPhone 17 Pro のシミュレーターで、デバッグ版を試しました。実機ではまだ試していません。くわしくは、それぞれの説明にあります。
