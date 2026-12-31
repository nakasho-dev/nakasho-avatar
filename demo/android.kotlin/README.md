# ねずみ Kotlin

卒業帽のねずみを Jetpack Compose と Filament で動かす Android のデモです。

## 必要なもの

- Android Studio、または JDK 21 と Android SDK(platform 37.2。Compose 1.13 は 37.1 以降が必要)
- Android 12 以降の端末かエミュレータ

## 開き方と動かし方

Android Studio では `demo/android.kotlin` を開いて実行します。コマンドでは次のとおりです。

```sh
cd demo/android.kotlin
./gradlew installDebug          # 端末に入れる
./gradlew testDebugUnitTest     # 動きの切り替えのテスト
```

SDK の場所は環境変数 `ANDROID_HOME` か `local.properties` の `sdk.dir` で指定します。
`assembleRelease` で作る APK には署名がありません。配布するときは自分の鍵で署名してください。

1 本指のドラッグで回し、2 本指で拡大し、ダブルタップで最初の向きに戻ります。

## ファイルの説明

`app/src/main/kotlin/dev/nakasho/avatar/demo/` にあります。

- `Motion.kt` — 動きの一覧と、次に何を再生するかを決める `MotionPlayer`
- `AvatarView.kt` — 3D 表示。Filament の `ModelViewer` を使い、クリップをなめらかに切り替える
- `MainActivity.kt` — 画面(タイトル、表示、12 個のボタン)

モデルは複製せず、ビルドのときにリポジトリの `models/` と `demo/common/` から assets に入れます(`app/build.gradle.kts`)。

## 自分のアプリに入れるとき

1. `Motion.kt` と `AvatarView.kt` をコピーする
2. `gradle/libs.versions.toml` にある Filament の 3 つのライブラリと Compose を追加する
3. `graduate-mouse.glb` と `shadow.glb` を `assets/` に置く
4. `AvatarView(player, orbit, modifier)` を置き、`player.request(Motion.Wave)` のように呼ぶ
5. R8 で縮める(`isMinifyEnabled = true`)なら、`app/proguard-rules.pro` の指定も写す。ないと、開くときに落ちることがある

`player` と `orbit` は `ViewModel` に持たせると、画面を回転しても保たれます。

絵の色をそのまま出すため、トーンマッピングをしていません。
影の濃さは、Filament の重ね方に合わせてコードで調整しています。

## 確かめたこと

- `assembleDebug`、`assembleRelease`(R8 あり)、`testDebugUnitTest`(9 件)、`lintDebug`(指摘なし)
- APK は GLB を 2 つとも無圧縮で含み、`.so` は 16 KB ページに対応(arm64-v8a、armeabi-v7a、x86_64)
- Android 12 と 16 のエミュレータ(描画はソフトウェア)に release 版(開発用の鍵で署名)を入れて:
  表示、縦横の回転、ホームからの復帰。ボタン、すわって待機、歩き出し、ドラッグ、ダブルタップは 12 だけ

確かめていないこと: 実機、タブレット、2 本指の拡大、滑らかさと電池の使い方。
エミュレータは 1 秒に 1 コマほどなので、切り替えの混ざり方は目で確かめていません。
