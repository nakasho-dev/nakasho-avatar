# ねずみ MAUI

.NET MAUI で卒業帽のねずみを動かすデモです。ねずみは 3D エンジンの [Evergine](https://evergine.com/) で、Android では Vulkan、iOS では Metal を使って描きます。Web ビューは使わず、3D のコードもほとんどが Android と iOS で共通の C# です。Android 12 以降と iOS 26 以降が対象です。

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

## 知っておくこと

- アプリの大きさは、Android の APK(arm64 のみ)が約 39 MB、iOS の Release 版(実機向け、署名なし)が約 87 MB(zip にすると約 33 MB)です。Evergine が、ねずみには使わない物理計算などの部品も連れてくるためです。
- Evergine は無料で、商用のアプリにも使えますが、オープンソースではありません。条件は NuGet のパッケージに入っている LICENSE.txt にあります。
- Evergine を使ったアプリには、次の表示を入れる決まりがあります。このデモを元にしたアプリを配るときは、アプリの中の見える場所にも入れてください。
  - "ねずみ MAUI uses Evergine©, property of Plain Concepts, S.L.U."
  - "Evergine©, Copyright 2021 - 2026, Plain Concepts. All rights reserved."
- 前は Web ビューの中の three.js で描いていました。APK は約 21 MB と小さめです。その版は [16019aa の demo/maui](https://github.com/nakasho-dev/nakasho-avatar/tree/16019aaad30f260a232d7aa9180e9ebe9d665020/demo/maui) にあります。

## 確かめたこと

- Linux で Debug と Release(APK)のビルド。警告なし
- 同じ C# を PC の Vulkan で動かし、待機、手をふる、おどる、帽子投げ、すわるを three.js の絵とくらべた。ちがいは輪郭の細かい点だけ
- Android 16 のエミュレーターで Release 版を動かし、表示、ジャンプ、ドラッグ、2本指の拡大、2回たたく操作、縦横の回転、ホームからの復帰
- iOS は Mac(Xcode 27.3)で Debug 版をビルドし、iPhone 17 Pro(iOS 26.5)のシミュレーターで動かした。表示、ジャンプ、手をふる、帽子投げ、すわって立ちあがる、終わったあと待機に戻ること、ドラッグ、2本指の拡大、2回たたく操作、縦横の回転、ホームからの復帰。色は前の Web ビュー版と同じ
- iOS の実機向けの Release 版は、署名なしのビルドだけ。警告なし
- 実機向けと同じく使わない部品を削った iOS の Release 版を、同じシミュレーターで開き、表示だけ
- Pixel 8(Android 17)で Release 版を標準の実行部品(Mono)のまま動かし、表示、手をふる、終わったあと待機に戻ること、ドラッグ、2回たたく操作、ホームからの復帰。画面の部品の大きさも正しい
- Pixel 8 での滑らかさは、20 秒ずつ測って、待機、おどる、ドラッグのどれも毎秒 58〜60 コマ。直す前は 22〜26 コマだった

Pixel 8 で遅かったわけは2つです。輪郭をなめらかにする MSAA x4 に1コマ約 16 ミリ秒かかっていたので、Android では縦横2倍の大きさで描いて縮めるようにしました。頂点を動かす計算にも 7〜10 ミリ秒かかっていたので、OS の PerformanceHint で必要な速さを伝え、約 3 ミリ秒にしました。メモリは約 630 MB 使います。

Android のエミュレーターは CPU をソフトウェアでまねるもので、.NET の標準の実行部品(Mono)では計算がくるい、画面の部品の大きさがおかしくなりました。何もない MAUI のアプリでも同じだったので、エミュレーターでは `-p:UseMonoRuntime=false` を付けて試しました。

確かめていないこと: iOS の実機、Pixel 8 のほかの Android の実機、Android 16 より前の版、電池の使い方。Pixel 8 では、2本指の拡大と縦横の回転を試していません。
