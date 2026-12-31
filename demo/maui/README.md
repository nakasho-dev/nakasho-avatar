# ねずみ MAUI

.NET MAUI で卒業帽のねずみを動かすデモです。タイトルとボタンは MAUI の部品、ねずみは `HybridWebView` の中の three.js で描きます。Android 12 以降と iOS 26 以降が対象です。

## 必要なもの
- .NET 10 SDK
- Android: `dotnet workload install maui-android`、Android SDK(API 36)、JDK 21
- iOS: Mac、Xcode(ワークロードが求める版)、`dotnet workload install maui-ios`
- **Android System WebView 94 以降**。同梱の three.js が古い Web ビューでは読めません。Google Play のある端末はふつう更新済みですが、更新していない Android 12 や古いエミュレーターでは「表示できませんでした」と出ます

## 開き方と動かし方
このフォルダで実行します。モデルと three.js はリポジトリの `models/`、`demo/common/`、`viewer/three/` から取りこむので、リポジトリ全体が必要です。

```
dotnet build -t:Run -f net10.0-android
dotnet build -t:Run -f net10.0-ios      # Mac のみ
```

指でなぞると回り、2本指で拡大、2回たたくと元の向きに戻ります。

## ファイルの説明
- `Motions.cs` … 動きの一覧と `MotionPlayer`(次にどの動きを流すか)
- `MouseView.cs` … 立体表示。`HybridWebView` とページのやりとり
- `Resources/Raw/avatar/` … ページ本体(`index.html`、`avatar.js`)
- `MainPage.cs` … 画面(縦長と横長の配置、ボタン)
- `App.cs`、`MauiProgram.cs`、`Platforms/` … アプリの土台

## 自分のアプリに入れるとき
1. `Motions.cs`、`MouseView.cs`、`Resources/Raw/avatar/` をコピーする(名前空間は合わせて変える)
2. `AvatarDemo.csproj` の `MauiAsset` の行を足し、three.js とモデルの場所を書きかえる
3. 画面に置いて、動きを頼む

```csharp
var player = new MotionPlayer();
layout.Add(new MouseView(player));
player.Request(Motion.Wave);
```

C# からページへは `play(名前, 番号, くり返すか)` を呼び、ページからは `ready`、`finished:番号`、`error:内容` が届きます。`error` の内容は端末のログに `MouseView:` で出ます。

## 確かめたこと

- Linux で Debug と Release(APK)のビルド。警告なし。APK にはページ、three.js、GLB 2つが1つずつ入り、minSdk 31、インターネットの権限はなし
- Android 12 と 16 のエミュレーター(Web ビュー 133)で Release 版を動かし、表示、縦横の回転、ホームからの復帰。ボタン、すわって待機、歩き出し、ドラッグ、2回たたく操作は 12 だけ
- ページだけを PC の Chromium で動かし、12の動きの全部、終了の通知、切りかえ、2本指の操作、縦横の大きさ
- iOS は iPhone 17 Pro(iOS 26.5)のシミュレーターでデバッグ版を動かし、表示、ボタン、ドラッグ、2本指の拡大、2回たたく操作、縦横の回転。ワークロードが求める Xcode 27.1 ではなく 27.3 だったので、`-p:ValidateXcodeVersion=false` を付けてビルド

使ったエミュレーターは CPU をソフトウェアでまねるもので、計算のくせが本物と2か所ちがいます。それを避けるため、アプリには部品の大きさを直す1ファイルを足し、Web ビューも1か所書きかえて試しました。本物の端末とふつうのエミュレーターでは要りません。

確かめていないこと: 実機、滑らかさと電池の使い方。

## 知っておくこと

- 帽子投げでは、帽子の上がいちばん高いところで少し画面の外に出ます
- Web ビューの中の処理が落ちると、アプリも終了します(.NET MAUI の決まった動きのまま)
