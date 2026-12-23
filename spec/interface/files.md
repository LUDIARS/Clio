# ファイルの形

どれも UTF-8 の JSON。同じ名前の項目が 2 回あるもの、`NaN` は誤り。
Clio の形 (`clio-` で始まる `schema`) は、抽象アセットを除いて、知らない項目があれば誤りにする (綴り間違いが黙って効かなくなるのを防ぐ)。
パスは `/` 区切りの相対パスだけ。置き場の外を指すもの (リンクを辿った先も含む) は読まずに誤りにする。

## プロジェクト (`clio-project-v1`)

ゲームのリポに 1 つ置く。パスはこのファイルのあるフォルダから。

| 項目 | 必須 | 内容 |
|---|---|---|
| `assets` | ○ | アセットの置き場。台帳と対応表の `file` はここから |
| `depot` | ○ | 台帳のファイル (`import` が作る) |
| `vocabulary` | ○ | 語彙のファイル |
| `requests` | ○ | 抽象アセットのフォルダ。下の `*.json` を全部読む |
| `lock` | ○ | 対応表のファイル |
| `licenses` | ○ | 使ってよい権利の名前。`unknown` は書けない |
| `situations` | | 場面の定義のフォルダ (`*.situation.json`) |
| `threshold` | | 自動で入れる点。既定 20 |
| `sound_tag_rules` | | 音のタグの規則。無ければ `config/metadata/sound_tag_rules.json` |
| `kinds` | | ゲームが足す種別。`{"sound.se": {"maker": "sound_synthesis"}}` |
| `sources` | | 取り込みの出どころ |

`sources` の 1 件は `{id, type, path, license}` と、種類ごとの項目。`license` を省くと `unknown` になり、候補にならない。
`id` が `produced` の出どころは作成の依頼の成果で、人が選ぶまで対応表に入らない。

| `type` | 読むもの | 種類ごとの項目 |
|---|---|---|
| `folder` | フォルダのファイル | `include`・`exclude` (パスの型)、`kinds` (`path`・`name` で決める規則)、`kind` (既定) |
| `look` | `.look` (`名前=値` の行) | `exclude` |
| `sonus` | Sonus のプロジェクト | `exclude`、`kinds` (Event を `name`・`bus`・`category` で決める規則)、`kind` (既定 `sound.sfx`) |

`kinds` の規則は上から見て、`match` の型が全部合った最初のものを使う: `{"match": {"bus": "Ambience"}, "kind": "sound.ambience"}`。型は `*`・`?`・`[...]`。

### 種別と作り手

| 種別 | 作り手 (`maker`) |
|---|---|
| `sound.sfx`・`sound.ambience` | `sound_synthesis` |
| `look.preset` | `look_tuning` |
| `image.backdrop`・`vfx.effect` | `art_production` |
| `sound.music`・`look.lut`・`sound.snapshot`・`sound.bus`・`sound.music_event` | `human` |

## 語彙 (`clio-vocabulary-v1`)

```json
{"schema": "clio-vocabulary-v1", "version": "1",
 "tags": [{"tag": "harbor", "groups": ["place"], "aliases": ["port", "港"]}]}
```

- `version` は文字列。対応表に写す。
- `groups` は、そのタグを値に使える観察カードの項目: `setting`・`place`・`time`・`weather`・`activity`・`light_level`・`light_source`・`light_tone`・`subject`・`mood`・`sound_source`。省ける。
- `aliases` は同じ意味の別の書き方。省ける。`label` (表示用の名前) を書いてもよいが、照合には使わない。

## 抽象アセット (`clio-asset-request-v1`)

形は Ergo の統合設計 4.2。1 件 1 ファイル。ファイルの名前は自由 (Ergo は `id` の `/` を `__` にした `<id>.asset.json` で書き出す)。

| 項目 | 必須 | Clio の使い方 |
|---|---|---|
| `id` | ○ | 小文字の英数字・`-`・`_` を `/` でつなぐ。対応表では `asset:<id>`。名前の手掛かりにもなる |
| `kind` | ○ | 取得範囲 |
| `tags.must`・`tags.want` | | `must` は全部要る。`want` は点になる。語彙に無い `must` は誤り、`want` は知らせて数えない |
| `constraints` | | `loop`・`min_seconds`・`max_seconds`・`license`。ほかの項目は誤り |
| `intent`・`evidence` | | 不足の一覧に載せる |
| `bind`・`origin` | | 読まない |

## 添え書き (`clio-asset-note-v1`)

素材の隣の `<ファイル名>.clio.json`。全部省ける。

```json
{"schema": "clio-asset-note-v1", "description": "夜の港。静かな波", "loop": true, "seconds": 24,
 "name": "waves", "kind": "sound.ambience", "license": "cc0", "tags": ["quiet"]}
```

WAV は長さとループを自分で読む。書いてあれば添え書きを取る。WAV でない音は、書かないと長さとループが「分からない」になる。

## 台帳 (`clio-depot-v1`)

```json
{"schema": "clio-depot-v1", "items": [
  {"id": "sonus:state:Music/Harbor/harbor_calm", "kind": "sound.music", "name": "harbor_calm",
   "ref": {"name": "state:harbor_calm"},
   "tags": [{"tag": "night", "by": "source"}, {"tag": "quiet", "by": "human"}],
   "attributes": {"event": "Music/Harbor", "loop": true},
   "source": "sonus", "license": "owned", "hash": "sha256:..."}]}
```

- `ref` は `file` か `name` の 1 つ。`name` の前には `state:`・`event:`・`snapshot:`・`bus:` が付く。
- `attributes` のうち `loop`・`seconds`・`description` を Clio が使う。分からないものは書かない。
- 出どころから消えた項目には `"available": false` が付く。

## タグの束 (`clio-tag-batch-v1`)

画面を見るモデルか人が付けたタグを入れる。`by` は `vlm` か `human`。
書いた項目の、同じ `by` のタグだけを置き換える。

```json
{"schema": "clio-tag-batch-v1", "by": "vlm",
 "items": [{"id": "look:look/night_teal.look", "tags": ["night", "cool"]}]}
```

## 音のタグの規則 (`clio-sound-tag-rules-v1`)

```json
{"schema": "clio-sound-tag-rules-v1", "rules": [{"tag": "long", "when": {"min_seconds": 20}}]}
```

`when` は `loop`・`min_seconds`・`max_seconds`。書いた条件が全部成り立てばタグが付く。

## 対応表 (`ergo-situation-assets-lock-v1`)

形の正本は Ergo の `spec/plan/2026-12-23-situation-tool-and-stage.md` 3.6。Clio が足すのは `clio` というキーだけ。

```json
{
  "schema": "ergo-situation-assets-lock-v1",
  "clio": {"depot": "sha256:...", "vocabulary": "1", "threshold": 20},
  "entries": [
    {"asset": "asset:harbor-night/ambience", "kind": "sound.ambience", "state": "resolved",
     "file": "audio/harbor_night_waves.wav", "tags": ["harbor", "night"], "by": "auto",
     "clio": {"item": "audio:audio/harbor_night_waves.wav",
              "score": {"total": 22,
                        "tags": [{"tag": "quiet", "points": 10, "from": "request"},
                                 {"tag": "night", "points": 10, "from": "situation:harbor-night"}],
                        "name": {"match": "part", "parts": ["harbor"], "points": 2}}}},
    {"asset": "asset:harbor-night/crane", "kind": "sound.sfx", "state": "missing"}
  ]
}
```

- 表の `clio`: 自動の行を決めたときの台帳の版、語彙の版、閾値。
- `resolved` の行の `clio`: 台帳の項目と点の内訳。
- `ambiguous` の行の `clio`: `why` (`tie`・`below_threshold`・`needs_adoption`)、候補の数、上から 8 件の候補と内訳。
- `by` が `human`・`ai` の行は、読んだとおりに書き戻す。`resolved` なのに `by` の無い行は誤り。

## 不足の一覧 (`clio-shortages-v1`)

| 項目 | 内容 |
|---|---|
| `asset`・`kind`・`maker` | 何が足りないか、誰が作るか |
| `intent`・`tags`・`constraints` | 欲しい内容 |
| `used_in` | 使う場面と説明 |
| `evidence`・`near` | 根拠の画面のパスと、落ちた理由つきの近い実物。`--audience shots` だけ |
| `evidence_withheld` | 伏せた画面の数。`--audience text` だけ |
| `request_gone` | 要求のファイルがもう無い行 |
