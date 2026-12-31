# 卒業帽のねずみ

卒業帽をかぶった白いねずみの、動かせる3Dキャラクターです。Android、iOS、Windows、Web で使えます。

![正面、斜め前、真横、斜め後ろ、背面から見た姿](docs/five-views.png)

| ペタペタ歩く | 手をふる | おどる | 帽子投げ |
|:---:|:---:|:---:|:---:|
| <img src="docs/walk.gif" width="200" alt="歩くねずみ"> | <img src="docs/wave.gif" width="200" alt="手をふるねずみ"> | <img src="docs/dance.gif" width="200" alt="おどるねずみ"> | <img src="docs/hat-toss.gif" width="200" alt="帽子を投げるねずみ"> |

ほかに、待機、走る、ジャンプ、おじぎ、話す、すわる、すわって待機、立ちあがる、の動きがあります。まばたき、にっこり、口の形などの表情も付けられます。

## どのファイルを使うか

| 使う場所 | `models/` の中のファイル |
|---|---|
| Android、Windows、Web | `graduate-mouse.glb` |
| iPhone、iPad で開いて見る | `graduate-mouse-idle.usdz`、`-walk.usdz`、`-wave.usdz`、`-dance.usdz` |
| iPhone、iPad のアプリに組みこむ | `graduate-mouse-all.usdz` |
| Unity、Unreal Engine | `graduate-mouse.fbx` と `mouse_color.png` |

動きと表情の名前、時間、Unity と Unreal Engine での材質は [docs/使い方.md](docs/使い方.md) にあります。

Android と iOS のアプリで動かす見本は [demo/](demo/README.md) にあります。Kotlin、Swift、Compose Multiplatform、.NET MAUI の4つです。

## 画面で動かして見る

[Node.js](https://nodejs.org/) を入れて、このフォルダで次を実行します。

```bash
npm start
```

ブラウザーで http://localhost:8080/viewer/ を開くと、動き、表情、ポーズ、見る向きを変えられます。

## フォルダ

| フォルダ | 中身 |
|---|---|
| `models/` | できあがった3Dファイル |
| `viewer/` | ブラウザーで動かして見るページ |
| `demo/` | Android と iOS のアプリの見本 |
| `source/` | モデルを作るプログラム。形、色、動きを変えたいときは [source/README.md](source/README.md) へ |
| `docs/` | 使い方と、この説明の画像 |

## 確かめたこと

- GLB は glTF の検査、USDZ は ARKit の検査で、どちらもエラーなし
- 操作ページは Chromium で確認(`npm install` のあと `npm test`)
- 実物のスマートフォン、Unity、Unreal Engine ではまだ試していない

## 使っているもの

`viewer/three/` は [three.js](https://threejs.org/) r187 です([MIT License](viewer/three/LICENSE))。
