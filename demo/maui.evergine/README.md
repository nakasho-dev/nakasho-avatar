# ねずみ MAUI + Evergine

.NET MAUI で卒業帽のねずみを動かすデモの、Web ビューを使わない版です。ねずみは 3D エンジンの [Evergine](https://evergine.com/) で、Android では Vulkan、iOS では Metal を使って描きます。画面と動きは [maui](../maui/README.md) と同じです。Android 12 以降と iOS 26 以降が対象です。

## 必要なもの
- .NET 10 SDK
- Android: `dotnet workload install maui-android`、Android SDK(API 36)、JDK 21
- iOS: Mac、Xcode(ワークロードが求める版)、`dotnet workload install maui-ios`

Evergine は NuGet から自動で入ります。Evergine Studio は要りません。

## 開き方と動かし方
このフォルダで実行します。モデルはリポジトリの `models/` と `demo/common/` から取りこむので、リポジトリ全体が必要です。

```
dotnet build -t:Run -f net10.0-android
dotnet build -t:Run -f net10.0-ios      # Mac のみ
```

指でなぞると回り、2本指で拡大、2回たたくと元の向きに戻ります。

## ファイルの説明
Android と iOS で共通:
- `Avatar/` … ねずみの読みこみ、動き、カメラ。`Shaders/` は色を塗る小さなプログラムで、`unlit.hlsl` が元、`.spv`(Android)と `.metal`(iOS)が変換したもの
- `Evergine/` … 描く準備と1コマの処理、指の操作
- `MouseView.cs`、`MainPage.cs`、`Motions.cs` … 立体表示の部品、画面、動きの一覧

OS ごと:
- `Platforms/Android/EvergineViewHandler.cs`、`Platforms/iOS/EvergineViewHandler.cs` … 描く先の画面を作り、更新に合わせて描く

`unlit.hlsl` を変えたら、`Avatar/Shaders/build.sh` で変換しなおします(glslang と spirv-cross が必要)。

## Web ビュー版とのちがい

| | maui(three.js) | maui.evergine |
|---|---|---|
| 3D の表示 | Web ビューの中 | ネイティブの画面 |
| 3D のコード | JavaScript | C# |
| APK の大きさ(arm64 のみ) | 約 21 MB | 約 39 MB |
| Android System WebView | 94 以降が必要 | 要らない |

- iOS の Release 版(実機向け、署名なし)は約 87 MB、zip にすると約 33 MB です。
- 大きくなるのは、Evergine がねずみには使わない物理計算などの部品も連れてくるためです。
- 動きが切りかわる途中でさらに切りかえると、間の姿勢が Web ビュー版と少しちがいます。
- Evergine は無料で、商用のアプリにも使えますが、オープンソースではありません。条件は NuGet のパッケージに入っている LICENSE.txt にあります。

## 確かめたこと

- Linux で Debug と Release(APK)のビルド。警告なし
- 同じ C# を PC の Vulkan で動かし、待機、手をふる、おどる、帽子投げ、すわるを three.js の絵とくらべた。ちがいは輪郭の細かい点だけ
- Android 16 のエミュレーターで Release 版を動かし、表示、ジャンプ、ドラッグ、2本指の拡大、2回たたく操作、縦横の回転、ホームからの復帰
- iOS は Mac(Xcode 27.3)で Debug 版をビルドし、iPhone 17 Pro(iOS 26.5)のシミュレーターで動かした。表示、ジャンプ、手をふる、帽子投げ、すわって立ちあがる、終わったあと待機に戻ること、ドラッグ、2本指の拡大、2回たたく操作、縦横の回転、ホームからの復帰。色は Web ビュー版と同じ
- iOS の実機向けの Release 版は、署名なしのビルドだけ。警告なし
- 実機向けと同じく使わない部品を削った iOS の Release 版を、同じシミュレーターで開き、表示だけ

Android のエミュレーターは CPU をソフトウェアでまねるもので、.NET の標準の実行部品(Mono)では計算がくるい、画面の部品の大きさがおかしくなりました。何もない MAUI のアプリでも同じだったので、エミュレーターでは `-p:UseMonoRuntime=false` を付けて試しました。

確かめていないこと: iOS と Android の実機、Android の標準の実行部品での表示、滑らかさと電池の使い方。iOS のための直しのあと、Android では表示、手をふる、ドラッグ、縦横の回転、ホームからの復帰だけをもう一度確かめました。
