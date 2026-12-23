# Clio モジュール設計書

## 1. 概要

Clioはリソースを抽象化し、嗜好 (ゲームの場面が欲しがるもの) に合うオブジェクトを、手元の実物から選ぶモジュールです。

### 名前の由来

Clio（クレイオ）— 記憶と記録を司るミューズに由来し、リソースの発見・取得・管理を担います。

## 2. アーキテクチャ

```
┌─────────────────────────────────────────────────┐
│                   Clio Module                    │
│                                                  │
│  ┌───────────┐  ┌────────────┐  ┌────────────┐  │
│  │  Depot    │  │  Acquirer  │  │  Metadata  │  │
│  │ (共用デポ) │  │ (取得レンジ)│  │  Store     │  │
│  └─────┬─────┘  └─────┬──────┘  └─────┬──────┘  │
│        │              │               │          │
│        └──────┬───────┴───────┬───────┘          │
│               │               │                  │
│        ┌──────▼──────┐ ┌─────▼───────┐          │
│        │  Resolver   │ │  Preference │          │
│        │ (リソース解決)│ │  Adapter    │          │
│        └─────────────┘ │ (嗜好連携)   │          │
│                        └─────────────┘          │
└─────────────────────────────────────────────────┘
         ▲                      ▲
         │                      │
   リザーブ環境            外部嗜好モジュール
```

## 3. コンポーネント詳細

ゲームの場面 (シチュエーション) が欲しがる**抽象アセット**を、手元の実物に結び付けて**対応表**に固定する。
動くのは開発のときだけで、ゲームは対応表を読むだけ。決めたことと理由は
[`spec/plan/2026-12-24-situation-asset-resolve.md`](spec/plan/2026-12-24-situation-asset-resolve.md)、
ファイルの形は [`spec/interface/files.md`](spec/interface/files.md) にある。

### 3.1 Depot（共用デポ）

使ってよいかもしれない実物の台帳。

- **役割**: 実物の登録・参照・更新
- **項目**: `{id, kind, name, ref, tags, attributes, source, license, hash}`。`ref` はファイルか、プロジェクトの中の名前
- **入れ方**: 取り込みの口 (`src/importer/`)。素材フォルダ、Sonus のプロジェクト、絵のプリセット。出どころごとに 1 部品
- **置き場所**: `src/depot/`。台帳のファイルはゲームのリポに置く

### 3.2 Acquirer（取得レンジ）

候補にしてよい実物の範囲を決める。ここで落ちたものには点を付けない。

- **条件**: 種別が同じ、必ず要るタグが全部ある、制約 (ループ・長さ) を満たす、使ってよい権利
- **分からないものは満たさない**
- **置き場所**: `src/acquirer/`

### 3.3 Metadata Store（メタデータ管理）

- **語彙**: 使ってよいタグの一覧。無いタグは採らない
- **タグ**: 誰が付けたか (`source`・`vlm`・`human`) を残す。人が付けたタグは自動で書き換えない
- **文字からのタグ付け**: 音は、名前・説明・長さ・ループかどうかから規則で付ける
- **置き場所**: `src/metadata/`、既定の規則は `config/metadata/`

### 3.4 Resolver（リソース解決）

- **採点**: 欲しいタグ 1 つにつき +10、名前の完全一致 +5、名前の一部 +2。内訳を対応表に残す
- **状態**: `resolved` (単独で首位、閾値以上)、`ambiguous` (人が選ぶ)、`missing` (候補なし)
- **置き場所**: `src/resolver/`。対応表の読み書きは `src/lockfile/`、`missing` の一覧は `src/shortage/`

### 3.5 Preference Adapter（嗜好連携）

嗜好は、場面の要求のこと。口は「欲しいタグ」を返すだけで、点は Resolver だけが付ける。

- **実装**: 抽象アセット自身の `want`、場面の `describe` と `needs`
- **ゲームごとの好み**: 同じ口の部品を足す
- **置き場所**: `src/adapter/`

## 4. ディレクトリ構成

```
Clio/
├── DESIGN.md
├── README.md
├── config/                # Clio が持つ既定値
│   ├── kinds.json         # 種別と、不足したときの作り手
│   └── metadata/
│       └── sound_tag_rules.json
├── examples/night_harbor/ # 架空の「夜の港」
├── spec/                  # 設計、ファイルの形、ドメイン
├── src/
│   ├── clio.py            # 入口
│   ├── cli/               # コマンド
│   ├── common/            # JSON、パス、文字、誤り
│   ├── project/           # プロジェクトのファイル、種別
│   ├── depot/
│   ├── metadata/
│   ├── importer/
│   ├── request/           # 抽象アセット
│   ├── acquirer/
│   ├── adapter/
│   ├── resolver/
│   ├── lockfile/          # 対応表
│   ├── shortage/          # 不足の一覧
│   └── check/             # 検査
└── tests/
```

## 5. データフロー

```
1. 取り込みの口 → 実物の下書き → 文字からのタグ付け → Depot
2. 画面を見るモデルと人のタグ → Metadata → Depot
3. 抽象アセット + 場面の定義 → Preference Adapter → 欲しいタグ
4. Depot → Acquirer → 範囲に入る実物
5. Resolver → 採点 → 3 つの状態
6. 対応表 (人と AI が決めた行はそのまま) → ゲームが読む
7. missing の行 → 不足の一覧
```

## 6. 外部インターフェース

### 6.1 嗜好の口

```python
class PreferenceAdapter(Protocol):
    def wanted_tags(self, request: AssetRequest) -> Iterable[WantedTag]:
        """この抽象アセットに欲しいタグと、それを欲しがっているもの"""
```

### 6.2 Clio メインAPI

```python
class Clio:
    def __init__(self, project_file: Path, adapters: Iterable[PreferenceAdapter] = ()): ...
    def import_assets(self, only: str | None = None): ...  # 出どころ → 台帳
    def tag(self, batch_file: Path): ...                   # 届いたタグ → 台帳
    def resolve(self) -> Resolution: ...                   # 対応表を作る (書かない)
    def write_lock(self, resolution: Resolution) -> bool: ...
    def shortages(self, audience: str) -> bytes: ...
    def check(self) -> list[Finding]: ...
```

## 7. 設計方針

- **疎結合**: 各コンポーネントは独立して差し替え・テスト可能
- **設定駆動**: 出どころ・権利・閾値・種別はJSONの設定ファイルで管理し、コード変更なしで調整可能
- **プラグイン方式**: 嗜好モジュールはアダプタ経由で接続し、異なる嗜好データソースに対応
- **段階的実装**: Depot → Metadata → Acquirer → Adapter → Resolver の順で実装
