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

## ライセンス

プログラムと、ねずみのキャラクターで、ライセンスがちがいます。

| もの | ライセンス | 商用 |
|---|---|---|
| プログラムと説明文 | [MIT License](LICENSE) | できる |
| ねずみのキャラクター(3Dモデルと画像) | [CC BY-NC 4.0](LICENSES/CC-BY-NC-4.0.txt) | できない |

キャラクターにあたるのは、次のものです。

- `models/` の3Dモデルと画像
- `docs/` の画像
- `demo/` のアプリのアイコンと起動画面の画像
- `source/assets/` の画像
- `source/` のプログラムで作った、ねずみの3Dモデルと画像

元のイラストは、画像生成AIの Gemini で作りました。作者名は「nakasho」と書いてください。デモを商用のアプリに使うときは、ねずみを自分のキャラクターに差しかえてください。

次のものは、それぞれのライセンスに従います。

| もの | ライセンス |
|---|---|
| `viewer/three/`([three.js](https://threejs.org/) r187) | [MIT License](viewer/three/LICENSE)(three.js authors) |
| `source/quads.py`、`source/uvmap.py`、`source/export.py`、`source/exportcheck.py`(Blender の機能を呼び出すプログラム) | [GPL-3.0-or-later](LICENSES/GPL-3.0-or-later.txt) |
| `demo/` の `gradlew`、`gradlew.bat`、`gradle-wrapper.jar`([Gradle](https://gradle.org/)) | Apache License 2.0 |
| Compose Multiplatform のデモがビルドのときに取りこむ [filament-kmp](https://github.com/Erkko68/filament-kmp)(このリポジトリには入っていません) | Apache License 2.0 |
| MAUI のデモがビルドのときに取りこむ [Evergine](https://evergine.com/)(このリポジトリには入っていません) | Evergine の独自のライセンス。くわしくは [demo/maui](demo/maui/README.md) へ |
