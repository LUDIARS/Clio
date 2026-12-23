# Clio

ゲームの場面が欲しがる素材 (「夜の港の環境音」のような**抽象アセット**) を、手元の実物に結び付ける道具です。
結果は対応表 `assets.lock.json` に固定し、ゲームはそれを読むだけです。

- 開発のときだけ動きます。ネットワークには出ません。
- 同じ台帳と同じ要求からは、毎回同じバイト列の対応表が出ます。
- 迷うときは自動で入れず、人に渡します。なぜ選んだかは対応表に残ります。

設計は [`DESIGN.md`](DESIGN.md)、ファイルの形は [`spec/interface/files.md`](spec/interface/files.md) にあります。

## 使い方

Python 3.11 以上。ほかに入れるものはありません。このリポの一番上で実行します。

```sh
P=examples/night_harbor/clio.project.json

python -m src.cli import    --project $P   # 素材を台帳に入れる
python -m src.cli tag       --project $P --file examples/night_harbor/clio/look_tags.json   # 絵のタグを入れる
python -m src.cli resolve   --project $P   # 対応表を書く (--dry-run で書かずに見る)
python -m src.cli shortages --project $P   # 足りない素材の一覧 (画面のパスなし)
python -m src.cli check     --project $P   # 対応表が今の台帳と要求に合っているか
```

`shortages --audience shots` は、根拠の画面のパスと惜しかった実物も出します。画面を渡してよい相手にだけ使います。

終了コードは、0 が成功、1 がファイルの中身の誤り、2 が引数の誤りです。

対応表の `ambiguous` の行は、人が実物を選んで `state` を `resolved`、`by` を `human` にします。
その行は、解決し直しても変わりません。

## テスト

```sh
python -m unittest
```
