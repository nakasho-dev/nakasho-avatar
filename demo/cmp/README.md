# ねずみ CMP

卒業帽のねずみを、Compose Multiplatform の 1 つの画面で Android と iOS に出すデモです。
3D だけは、Android では Filament、iOS では RealityKit で描きます。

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
| `shared/src/commonMain/…/AvatarView.kt` | 3D 表示の共通の形(`expect`) |
| `shared/src/androidMain/…/AvatarView.android.kt` | Android の 3D 表示(Filament) |
| `shared/src/iosMain/…/AvatarView.ios.kt` | iOS の 3D 表示を Compose にはめこむ |
| `shared/src/iosMain/…/MainViewController.kt` | Swift のアプリが呼ぶ入口 |
| `androidApp/` | Android のアプリ。モデルもここで assets に入れる |
| `iosApp/AvatarDemo/AvatarView.swift` | iOS の 3D 表示(RealityKit)。`demo/ios.swift` と同じもの |
| `iosApp/AvatarDemo/RealityKitAvatar.swift` | Kotlin と `AvatarView.swift` をつなぐ |

RealityKit は Kotlin から呼べないので、Swift で作った表示を `MainViewController` に渡しています。

## 自分のアプリに入れるとき

1. `Motion.kt` と 3 つの `AvatarView` を `shared` に入れ、`shared/build.gradle.kts` の依存を写す。
2. Android: `androidApp/build.gradle.kts` の `copyModels` と `noCompress` を写す。
   R8 で縮めるなら `proguard-rules.pro` の指定も写す。ないと、開くときに落ちることがある。
   `AndroidManifest.xml` の `configChanges` も写すと、回転しても動きが続く。
3. iOS: `iosApp/AvatarDemo/` の `AvatarView.swift`、`Motion.swift`、`RealityKitAvatar.swift` と
   `models/graduate-mouse-all.usdz` をアプリに加え、`MainViewController(makeAvatar:)` に渡す。

## 確かめたこと

- Android: デバッグ版とリリース版のビルド、lint(指摘なし)、`MotionPlayer` のテスト 9 件
- Android 12 と 16 のエミュレーターでリリース版を動かし、縦と横の表示、回転、ホームからの復帰を確認。
  ボタン、ドラッグ、2回たたく操作は 12 だけ
- iOS: Kotlin の部分のコンパイル(実機用とシミュレーター用)。Swift は、コンパイラーが書き出した
  ヘッダーと同じ宣言の仮の部品で型検査だけ
- iOS: Xcode が呼ぶ Gradle の段取りは、Linux で Mac のふりをした `--dry-run` で、並びとできた部品の置き場所だけ。
  Kotlin の部分は、Android SDK なしでもコンパイルできる
- iOS: Xcode 27.3 でビルドし、iPhone 17 Pro(iOS 26.5)のシミュレーターで、表示、ボタン、ドラッグ、2本指の拡大、2回たたく操作、縦横の回転

Android と iOS の実機は、まだ確かめていません。
