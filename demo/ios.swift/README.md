# ねずみ Swift

卒業帽のねずみを、SwiftUI と RealityKit で動かす iPhone、iPad 用のデモです。

## 必要なもの

- Mac と Xcode 26 以降
- iOS 26 以降の iPhone、iPad、またはシミュレーター

ほかのライブラリは使いません。

## 開き方と動かし方

1. リポジトリ全体を取ってくる(ねずみのモデルは `models/` のものを使うため)。
2. `AvatarDemo.xcodeproj` を Xcode で開く。
3. 上の一覧で動かす機器を選び、▶ を押す。

実機で動かすときは、Signing & Capabilities の Team で自分のチームを選びます。

ボタンで動きが変わります。ドラッグで回り、2本指で大きさが変わり、2回たたくと初めの向きに戻ります。

## ファイルの説明

| ファイル | 中身 |
|---|---|
| `AvatarDemo/Motion.swift` | 動きの一覧と、次の動きを決める `MotionPlayer` |
| `AvatarDemo/AvatarView.swift` | 3D 表示。読みこみ、材質、カメラ、動きの切りかえ |
| `AvatarDemo/ContentView.swift` | 画面。題名とボタン |
| `AvatarDemo/AvatarDemoApp.swift` | アプリの入口 |

## 自分のアプリに入れるとき

1. `Motion.swift` と `AvatarView.swift` をアプリに入れる。
2. `models/graduate-mouse-all.usdz` をアプリのターゲットに加える。
3. 画面に置く。

```swift
@State private var player = MotionPlayer()

AvatarView(play: player.play, onFinished: player.finished)
Button("手をふる") { player.request(.wave) }
```

背景の色は `AvatarStage` の `paper` で変えます。

## 確かめたこと

- Swift 6.2 で `MotionPlayer` を動かし、動きのつながりがすべて決めたとおり
- 全部入り USDZ から切り出す時間で、12の動きの最初と最後の姿勢が GLB と一致
- Apple の文書の宣言を写した仮の SwiftUI、RealityKit で、全ファイルの型検査が通る
- プロジェクトのファイルを Ruby の `xcodeproj` で開き、参照先と、▶ で起動するアプリの指定が正しい
- Xcode 27.3 でビルドし、iPhone 17 Pro(iOS 26.5)のシミュレーターで、表示、ボタン、ドラッグ、2本指の拡大、2回たたく操作、縦横の回転

実機での表示は、まだ確かめていません。
