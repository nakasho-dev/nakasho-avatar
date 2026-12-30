# 生成プログラム

卒業帽のねずみの 3D モデル (形・色・骨・動き) を、何もない状態から作り直します。
できあがりは `../models/` に入ります。

## 必要なもの

- Python 3.13 と `requirements.txt` のライブラリ
- Node.js 22 (絵の描画と検査に使います)

```
pip install -r source/requirements.txt
npm install                        # リポジトリの一番上で実行 (package.json はそこにあります)
npx playwright install chromium    # 描画に使うブラウザ
```

`viewer/three/` の three.js も使うので、リポジトリはまるごと使ってください。

iPhone 向けファイルの ARKit 検査だけは、古い usd-core が別に必要です。なくても他の検査は動きます。

```
pip install --no-deps --target source/usd25 usd-core==25.8
```

## 実行

```
python source/build_all.py            # すべて作る (CPU 時間で約 4 分)
python source/build_all.py clips      # 指定した工程から作り直す
```

工程: bake, mesh, quads, refine, parts, uvmap, paint, rig, clips, clipcheck, export, export_usdz, exportcheck。
途中で失敗するとそこで止まります。各工程の出力は `source/build/log_*.txt` にあります。
`build/` と `look/` は作業用で、自動で作られます。

## ファイル

| ファイル | 内容 |
|---|---|
| `build_all.py` | 全工程を順に実行 |
| `sdf.py`, `shape.py` | 体と頭のなめらかな形の定義 |
| `mesh1.py`, `quads.py`, `refine.py` | 形を細かい面にし、四角い面に張り直して整える |
| `parts.py` | 目・口・ひげ・帽子・しっぽなどの部品 |
| `uvmap.py`, `paint.py` | 展開図と色塗り |
| `assets/back_marks.png` | 背中の模様を写し取る元の絵 (原画の一部) |
| `outline.py`, `flat.py` | 輪郭線と、線画風の見た目の組み立て |
| `rig.py` | 骨と重み、姿勢の計算 |
| `restpose.py`, `motion.py`, `clips.py` | 基本の姿勢、動きの道具、各動作 |
| `clipcheck.py` | 動作の検査 (足すべり・めり込みなど) |
| `posed.py`, `pv.py`, `zoom.py`, `clipsheet.py`, `web/ink.*` | 確認用の画像を描く |
| `export.py`, `export_usdz.py` | GLB・FBX・USDZ の書き出し |
| `exportcheck.py`, `web/validate.js` | 書き出したファイルを読み直して検査 |

## 動作の追加

1. `clips.py` に関数を書き、`@clip("名前", "日本語名", フレーム数, くり返すか)` を付けます (30 コマ/秒)。
   フレーム番号を受け取って `Pose` を返します。既存の動作が手本です。
2. 名前を次の 4 か所の一覧に足します: `clips.py` の `CLIPS` の並び順、`clipcheck.py` と `export.py` の `ORDER`、
   `build_all.py` の `CLIPS`。
3. 動きを絵で確認します (`source/` で実行。`build/` ができている必要があります)。
   `python -c "import clips, clipsheet; clipsheet.sheet(clips.build(['名前'])['名前'][::4], 'look/move.png')"`
4. `python source/build_all.py clips` で書き出しまで行います。
   iPhone 向けの単独ファイルも欲しい場合は、`export_usdz.py` の `WANT` にも名前を足します。
