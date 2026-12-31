# ねずみ CMP

卒業帽のねずみを、Compose Multiplatform の 1 つの画面で Android と iOS に出すデモです。
3D の表示も、Android と iOS で同じ Kotlin のコードです。
[filament-kmp](https://github.com/Erkko68/filament-kmp) 0.12.1 を通して、どちらも Filament で描きます。

filament-kmp は、Google の Filament を Kotlin から使えるようにした、非公式のライブラリです(Apache License 2.0)。
まだ 1.0 より前なので、版を上げると書き方が変わることがあります。

## 必要なもの

- Android 用: JDK 21、Android SDK Platform 37.2(Compose Multiplatform 1.13 は 37.1 以降が必要)、Android 12 以降の端末
- iOS 用: Apple シリコンの Mac と Xcode 26 以降、JDK 21、iOS 26 以降の iPhone、iPad、またはシミュレーター。
  Android SDK は要らない

## 開き方と動かし方

先にリポジトリ全体を取ってきます(ねずみのモデルは `models/` のものを使うため)。

- Android: このフォルダを Android Studio で開き、`androidApp` を動かす。または `./gradlew :androidApp:installDebug`
- iOS: `iosApp/AvatarDemo.xcodeproj` を Xcode で開き、▶ を押す。Kotlin の部分は Xcode が自動でビルドする。
  実機では Signing & Capabilities の Team で自分のチームを選ぶ

iOS でつまずきやすいところ:

- Android Studio の中の JDK は、Xcode からは見えない。ターミナルで `/usr/libexec/java_home` が場所を答えれば大丈夫
- 開いてすぐは `No such module 'Shared'` と出ることがある。1度ビルドすると消える

テストは `./gradlew :shared:testAndroidHostTest` です。

## ファイルの説明

| ファイル | 中身 |
|---|---|
| `shared/src/commonMain/…/Motion.kt` | 動きの一覧と、次の動きを決める `MotionPlayer` |
| `shared/src/commonMain/…/App.kt` | 画面。題名とボタン |
| `shared/src/commonMain/…/AvatarView.kt` | 3D 表示。モデル、カメラ、動きの切りかえ、指の操作 |
| `shared/src/iosMain/…/MainViewController.kt` | Swift のアプリが呼ぶ入口 |
| `shared/build.gradle.kts` | 依存と、モデルを取りこむ `copyModels` |
| `androidApp/` | Android のアプリ |
| `iosApp/` | iOS のアプリ。Swift は、入口を呼ぶ `AvatarDemoApp.swift` だけ |

モデルは Compose のリソースとして入るので、Android も iOS も `models/graduate-mouse.glb` を使います。USDZ は使いません。

## 自分のアプリに入れるとき

1. `Motion.kt` と `AvatarView.kt` を `shared` の `commonMain` に入れる。
2. `shared/build.gradle.kts` の依存、`copyModels`、`compose.resources` を写す。版は `gradle/libs.versions.toml` にある。
   filament-kmp には Compose Multiplatform 1.13 以降、Android では AGP 9.1 以降と compileSdk 37.1 以降が必要。
3. Android: `androidApp/build.gradle.kts` の `noCompress` を写す。
   R8 で縮めるなら `proguard-rules.pro` の指定も写す。ないと、開いたとたんに落ちる。
   `AndroidManifest.xml` の `configChanges` も写すと、回転しても動きが続く。
4. iOS: `MainViewController()` を Swift から呼ぶ。Xcode のリンクの設定は足さなくてよい。

## 確かめたこと

- `MotionPlayer` のテスト 9 件と、リリース版の lint(指摘なし)
- Android: リリース版(R8 で縮めたもの)を Android 15 のエミュレーターで動かし、12 個のボタン、動きのつなぎ目、
  ドラッグ、2回たたく操作、縦横の回転、ホームからの復帰、閉じて開き直すことを確認。2本指の拡大はまだ
- Android の実機: 同じリリース版を Pixel 8(Android 17)で動かし、色、12 個のボタン、動きのつなぎ目、
  ドラッグ、2回たたく操作、縦横の回転、ホームからの復帰、閉じて開き直すことを確認。2本指の拡大はまだ。
  おどっている間は 1 秒に 60 コマ(画面も 60 Hz)、メモリーは約 290 MB
- iOS: Xcode 27.3 のデバッグ版を iPhone 17 Pro(iOS 26.5)のシミュレーターで動かし、12 個のボタン、動きのつなぎ目、
  ドラッグ、2本指の拡大、縦横の回転、ホームからの復帰を確認。2回たたく操作はまだ
- 背景はどちらも `#DFB97F` で、3D の場所とまわりの境目は見えない

iOS の実機は、まだ確かめていません。
