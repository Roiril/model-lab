# model-lab — Agent Instructions

3Dプリンター用モデルをBlender Python API (`bpy`) でコード化するプロジェクト。
ユーザーはモデルのアイデアを伝え、Claudeがスクリプトを書いて即座にブラウザで確認できる。

---

## 環境

| 項目 | 値 |
|------|-----|
| Blender | `C:/Program Files/Blender Foundation/Blender 5.1/blender.exe` |
| 実行 | `./run.sh models/<name>/model.py` |
| ビューワー起動 | `node server.js` |
| ビューワーURL | http://localhost:3000 |

## 検証

- テスト: `node --test viewer/*/*.test.mjs tools/*.test.js` と、unittest 形式の `py -3.11 tools/studio_plate_test.py`・`tools/test_studio_parts.py`・`tools/test_lattice_*.py`
- 現在 node の 56 件中 3 件（`viewer/lattice`）と `test_lattice_web.py` の 3 件が落ちる。c3・c4・c4-2 の `build/` が作業ツリーで消えているため（2026-11-30）
- 機構は `tools/mechgate.py check`、カタログは `node tools/catalog.js check`（どちらも下の「モデル作成ワークフロー」）
- 実物の確認: ビルドして、下の「ユーザーへの見せ方」の手順で `?model=<name>` を開く
- 考え方は `~/.claude/rules/verification.md`。

---

## ディレクトリ構成

```
models/<name>/
  params.py    # 寸法・定数のみ（単位: m）
  model.py     # bpyスクリプト本体（複数パーツは base.py / module.py など分割可）
lib/
  blender_utils.py   # clear_scene(), export_stl()
exports/             # 出力STLファイル（ビューワーが監視）
viewer/studio/       # Studio（共同編集 UI。/ で開く）。旧ビューワーは viewer/index.html（/legacy）
requests/            # Studio から届いた依頼（git 管理外）
tools/requests.py    # 依頼の一覧・要約・返信・待ち受け
server.js            # HTTP + WebSocket サーバー
```

---

## モデル作成ワークフロー

**動く部品・組み立て・既製部品の嵌め合いがある依頼（箱・機構・サーボで動く物）は、最初に [.claude/skills/mechanism-gate/SKILL.md](.claude/skills/mechanism-gate/SKILL.md)（スキル `mechanism-gate`） を読む。** 完了は `py -3.11 tools/mechgate.py check <name>` の exit 0 で決まる（自前の検証スクリプトや報告の文章では決まらない）。計器と閾値（`tools/mechgate*`・`lib/printmech/solid_meter.py`）はモデルの作業の中で変えない。

モデルを作成・派生・追加するときは先に [.claude/skills/model-catalog/SKILL.md](.claude/skills/model-catalog/SKILL.md) を読む。表示名と用途を `models/<name>/catalog.json` に記録する。分類の正本は `models/catalog-groups.json`。完了前に `node tools/catalog.js check` を実行する。既存のモデルIDを改名せず整理する。

SG92Rサーボと付属ホーンの正本は `models/sg92r-photo/`。2026-10-07にユーザーが形状を確定した。寸法は同フォルダの `params.py`、出典と仮値は `README.md` を参照する。旧 `models/sg92r/` と `models/horn/` は削除済み。単独の実寸モデルや計測UIを作り直さず、正本を更新する。古いスキルの計測UI手順よりこの指定を優先する。既存ロボットが使う `lib/servo_core.py` の値を正本として扱わない。既存ロボットの形状変更はその依頼の範囲で行う。

新しいモデルを作るとき、必ずこの順番で進める。

0. **依頼の共通条件を読む** — [.agent/rules/model-request.md](.agent/rules/model-request.md)。
   依頼文に無い項目はその既定で進め、報告は同ファイル §8 の欄（要件ごとの結果・決めたこと・譲ったこと・実物で確かめること）で出す
1. **寸法調査** — 実物がある場合は公式スペックを確認する
2. **`params.py` を先に書く** — 寸法・クリアランス・肉厚を定数化する
3. **`model.py` を書く** — `params.py` をインポートして使う
4. **ビルド実行** — `./run.sh models/<name>/model.py`（または下記の watch.py 経由）
5. **ビューワー確認** — サーバーが起動していなければ `node server.js` を起動する
6. **ユーザーへ報告** — 外形寸法・肉厚・設計上の判断を明示する

---

## 参考モデルを読む（3mf / STL）

ユーザーが既存の設計を「これを参考に」と渡してきたら、**画像ではなく 3mf を受け取る**。
3mf には寸法・部品構成・造形姿勢・スライス設定が数値で入っており、画像は 3mf から作れる。

```bash
# 寸法・穴径・部品名・造形姿勢・スライス設定を表で出す（Blender 不要）
py -3.11 lib/read_3mf.py "C:/Users/kouga/Downloads/<name>.3mf"

# 部品ごとに大きさをそろえた格子で描く（小さい部品が潰れない）
"C:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background \
  --python lib/import_3mf.py -- "<name>.3mf" exports/_ref.png --sheet
```

`--sheet` は部品ごとに倍率が違う。実寸は必ず `read_3mf.py` の表で読む。
`--assembled` を付けると造形プレート上の配置、無指定だと実寸のまま 1 列に並ぶ。

作るときの順番:

1. `read_3mf.py` を全参考ファイルに通し、**穴径・肉厚・クリアランスの実績値を集める**
2. その値を `params.py` に書く（自分で決めた数字より、実際に刷られた数字を優先する）
3. `--sheet` で描いて**部品の分け方**を見る（どこで割ったか、リブをどう入れたか）
4. 造形姿勢とサポート設定を見て、**サポート無しで刷れる向き**があるかを確かめる

### 刷るときに渡す形

STL を並べた 3mf にまとめる。プリンタは既存 3mf から読んだ X1C の値
（256 x 256 x 250mm / 手前左 18 x 28mm は除外域）に合わせてある。

```bash
py -3.11 tools/plate_3mf.py hug-arm-pla exports/hug-arm-upper-l.stl <...>
```

部品ごとの名前とフィラメント番号が入るので、スライサー側で見分けられる。
重なり・はみ出し・除外域を突き合わせて報告するので、その行を読んでから渡すこと。

そのまま印刷に送れる `.gcode.3mf` まで作るときは Bambu Studio の CLI を使う（実例: `models/servo-lid-cube/plate.py`）。
- ⚠⚠ **CLI は標準プロファイルの `inherits` をたどらない。** そのまま `--load-settings` に渡すと、第 1 層の補正 0・
  Cool Plate・充填 20% など CLI の内蔵既定値で切られる。`lib/bambu_profiles.py` の `resolve()` で平らにしてから渡す
- ユーザーの既定（既存プロジェクトから読んだ値）: X1C 0.4 / Textured PEI Plate / 0.20mm Standard / 補正 0.15 / 壁 2 / 充填 15%
- G-code を自分で読むときは **G2/G3（円弧近似）を円弧として展開する**。弦のまま読むと角や円周が「下に支えが無い」に見える
- 高さごとの層の厚みは `Metadata/layer_config_ranges.xml`。`<object id>` は `3D/3dmodel.model` の物体 id の小さい順の番号

### 読み取りの限界

`read_3mf.py` の円筒検出は面の法線から軸を求める。フィレットや球は落ちるが、
**低ポリのメッシュでは径が数 % 内側に出る**。0.1mm を争う嵌合は
表の値をそのまま使わず、`--sheet` の絵と突き合わせる。

同じ部品の参考が複数あると値が食い違うことがある（SG90 の取り付け穴間隔が
`SG90実寸.3mf` で 28.8mm、`つまむサーボ.3mf` で 27.6mm）。**食い違ったら公称値を調べ直す**。

---

## インタラクティブ・モデリング（Blender 共同編集）

ユーザーが Blender で目視確認しながら一緒に詰めるときのワークフロー。

### 役割分担

- **Claude**: コード編集後に `./run.sh models/<name>/model.py` を実行してビルド
- **Blender 側 watch.py**: `exports/<MODEL>.stl` の mtime を監視し、変化したらシーンをクリアして STL を再読込

ソース（`model.py` / `params.py`）の import キャッシュ問題が起きないよう、**watch.py はビルド成果物（STL）のみを監視**する設計。

### ユーザー側のセットアップ手順

1. Blender 起動
2. **Scripting** タブ → テキストエディタで [lib/watch.py](lib/watch.py) を Open
3. 上部の `MODEL = "<name>"` を編集対象モデル名に書き換え
4. **Run Script**（`Alt+P`）
5. コンソールに `[watch] watching ...` と出れば常駐開始
6. 以降、Claude がビルドする度に Blender のシーンが自動更新される

### Claude 側の振る舞い

- 編集後は **必ず** `./run.sh models/<name>/model.py` を実行する（watch.py は STL の mtime 変化でしか発火しない）
- ユーザーが「壊れた」「見えなくなった」等と言ったらすぐ前の状態に戻せるよう、大きな構造変更は段階的に行う
- 別モデルに切り替えるときは「watch.py の `MODEL` 定数を書き換えて Run Script し直してください」と案内する

### 注意

- watch.py は Blender 起動中のみ有効。Blender を閉じたら次回また Run Script 必要
- 再読込時は **シーン内の全オブジェクトが削除されて STL がインポートされる**。ユーザーが Blender で手動編集中の内容は失われる。手動で形をいじっているときはビルドを保留する
- ビューワー（http://localhost:3000）でも同じ STL を見られるので、Blender を閉じたいときはビューワーで代替可

---

## bpy スクリプト規約

### ファイルの先頭テンプレート

```python
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../lib"))
sys.path.insert(0, os.path.dirname(__file__))

import bpy
from blender_utils import clear_scene, export_stl
from params import *

clear_scene()
# --- modeling ---
export_stl("<model_name>")
```

### 単位

- Blender内部単位はメートル。`1mm = 0.001`
- `params.py` の定数はすべてメートルで書く
- コメントでmm値を併記する: `WALL = 0.002  # 2mm`

### Boolean 操作

```python
mod = base.modifiers.new("cut", "BOOLEAN")
mod.operation = "DIFFERENCE"
mod.object = cutter
mod.solver = "EXACT"          # EXACT を使う（FASTは非多様体が出やすい）
bpy.ops.object.modifier_apply(modifier="cut")
bpy.data.objects.remove(cutter, do_unlink=True)
```

### Transform の適用

スケール変更後は必ず `bpy.ops.object.transform_apply(scale=True)` を実行する。
Boolean前に適用しないと寸法がずれる。

### bmesh で手動メッシュを作るとき

`bm.faces.new()` の頂点順は **外側から見て反時計回り（CCW）** にする。
間違えると法線が内向きになり、Boolean EXACT が無効になる（削れない・結合されない）。
作成後に `bmesh.ops.recalc_face_normals(bm, faces=bm.faces)` を呼ぶと安全。

```python
bm = bmesh.new()
v = [bm.verts.new(c) for c in coords]
# 頂点順: 外から見てCCW
bm.faces.new([v[0], v[1], v[2], v[3]])
# ...
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)  # 法線を外向きに強制
bm.to_mesh(mesh)
bm.free()
```

⚠⚠ **凹んだ輪郭を n-gon の蓋（`bm.faces.new(poly)`）で閉じない。**
三角化が凹みをまたいで膜を張り、へこみが塞がって板になる（Blender 5.1 で実測）。
たちが悪いのは**体積も非多様体エッジ数も正しいまま**なところで、数値の検証では気づけない。
弧やくびれのある断面は、蓋も**四角形の帯**で作る（下端の点列と上端の点列を並べて quad で埋める）。
気づいた経緯は 2026-09-05 の pipe-foot-pair。ユーザーがビューワーで「変な面が一つある」と見つけた。

### Boolean カッターの配置

カッターの面がターゲットと **面一（coplanar）** だと Boolean が不安定になる。
カッターをターゲット表面より **0.5mm 程度突き出して** 配置する。

```python
# 悪い例: カッター上面 = ベース上面（面一）
dt.location = (0, 0, COVER_H)

# 良い例: カッターをわずかに突き出す
dt.location = (0, 0, COVER_H + 0.0005)
```

---

## 3Dプリント向け設計ガイドライン

| 項目 | 推奨値 |
|------|--------|
| 最小肉厚 | 1.2mm 以上（FDM）|
| クリアランス（はめ込み） | 0.2〜0.4mm per side |
| クリアランス（ゆるい） | 0.5〜0.8mm per side |
| Boolean solver | EXACT |
| メッシュ | 多様体（manifold）であること |
| エクスポート | `export_stl()` を使う（`bpy.ops.wm.stl_export`） |

---

## Studio（ユーザーと一緒に形を詰める UI）

http://localhost:3000 が Studio。ユーザーは面を選んで「ここを厚く」、断面に線を描いて「この線に沿って」と指示し、
「シュビーに送る」を押す。依頼は `requests/<model>/<id>/` に届く。

- 未対応の依頼はセッション開始時と発話時に hook（`.claude/hooks/studio-inbox.js`）が差し込む。差し込まれたらスキル `studio-inbox` に従う。Studio を開いている間は `tools/requests.py watch` を Monitor で張って待ち受ける。Codex には差し込みの hook も Monitor も無いので、作業を始めたら最初に `py -3.11 tools/requests.py list` を実行し、待つときは `tools/requests.py wait --agent codex`
- 受け方・読み方・返し方は **`.claude/skills/studio-inbox/SKILL.md`**（座標系・意図の意味・返信の書き方・やってよい操作の範囲）
- 直したら `py -3.11 tools/requests.py reply <id> "<何をどう変えたか>" --status done`。Studio 側で変更前と重ねて比べられる
- 設計の正本は `.agent/plans/2026-10-07_studio.md`、モジュールの約束は `viewer/studio/CONTRACT.md`

---

## ユーザーへの見せ方

モデルを作成・更新した後、必ず以下を伝える。

1. **⭐ ビューワーは「そのモデルを開いた状態」にして渡す**（2026-08-25 ユーザー指摘。
   モデルが 65 個あるので、URL だけ渡されると探すのに一苦労）。手順:
   - サーバーが起動していなければ `node server.js`（バックグラウンド実行）
   - `mcp__Claude_Browser__preview_start` で **`http://localhost:3000/?model=<name>`** を開く（Codex はブラウザペインが無いので、この URL を最終メッセージに書く）
   - `?model=` はカテゴリごと選択済みで開く。存在しない名前なら既定モデルへ落ちる
   - ブラウザペインが非表示だと canvas が 0x0 のままだが、表示すれば描画される（異常ではない）
   - URL は現在のモデルに追従するので、そのままリンクとして渡してよい
2. **外形寸法**: W × D × H mm で明記する
3. **設計上の判断**: クリアランス・肉厚・特記事項を簡潔に説明する
4. **次のアクション**: 「フィットが合わなければクリアランスを変えます」など

サーバーが起動していない場合は先に `node server.js` を起動する（`viewer/index.html` の `?model=` 対応は 2026-08-25 に追加）。

---

## スキル一覧

| スキル（Claude は `/名前`、Codex は `$名前`） | 用途 |
|----------|------|
| `/new-model <name>` | 新モデルのスキャフォールドを生成 |
| `/build <name>` | モデルをビルドしてビューワーに反映 |
| `/print-check <name>` | 3Dプリント適性チェック |

---

## ハーネス (.claude/) — Claude Code と Codex の共通の正本

Codex もこの CLAUDE.md と `.claude/` を読む（ルートの AGENTS.md は手で書かない。Codex の SessionStart hook が CLAUDE.md・常時 rules・MEMORY.md から組み立てる生成物で、git 管理外。`.agents/skills` は `.claude/skills` への junction で、Codex の SessionStart hook が作る。`.agents/` は gitignore）。知見はどちらのエージェントからも `.claude/` へ書く。

- **[memory/](.claude/memory/)** — 自動メモリ（`MEMORY.md` がインデックス、topic ごとに分割）。検証の落とし穴は `lattice-verified-assembly.md`、SG92R ホーンの左右は `sg92r-horn-orientation.md`
- **[skills/](.claude/skills/)** — `servo-robot-design`：1サーボ・ロボット（round/square-bot 等）とサーボ/ホーン嵌合部品・アクセサリの設計原則・落とし穴・ワークフロー集（サーボ機構/ホーン結合/配線/目耳/単位/boolean/検証/印刷分割を扱う。サーボ系を触る前に必読）
- **共通スキル `printable-mechanism-design`**（`~/.claude/skills/`。Codex も `~/.agents/skills/` から同じ物を読む）— 刷れる機構を設計・検証して、そのまま刷れる 3mf まで作る手順。ユーザーの依頼文の好み・形の規則・印刷部品だけの継ぎ手・検証の型・Bambu Studio CLI の罠。動く部品・組み立てがある依頼で読む
- **[hooks/](.claude/hooks/)** — プロジェクト固有 PreToolUse ガード、`studio-inbox.js`（Studio の未対応依頼を SessionStart / UserPromptSubmit で差し込む。Claude のみ）、`stop.js`（機構モデルのゲートが古い・赤のまま終わろうとしたら知らせる。Codex の Stop hook からも呼ぶ）
- **[skills/studio-inbox](.claude/skills/studio-inbox/SKILL.md)** — Studio の依頼の受け方・読み方・返し方
- **[skills/mechanism-gate](.claude/skills/mechanism-gate/SKILL.md)** — 機構の依頼の手順と完了条件（spec.json → build/ の契約 → `tools/mechgate.py check`）。ゲートの閾値は `tools/mechgate_lib/limits.py`、既製部品の仮値の台帳は `lib/printmech/parts_ledger.json`
- **[skills/model-catalog](.claude/skills/model-catalog/SKILL.md)** — モデルの表示名・用途・分類の記録
- **[skills/uhand-animation](.claude/skills/uhand-animation/SKILL.md)** — Hiwonder uHand の動き（クリップの追加と調整・確認・Unity への受け渡し）。入口は `py -3.11 models/hiwonder-uhand/anim.py`。検査が赤・書き出しが古いまま終えようとすると `stop.js` が知らせる
- **卓上ゲームの場面の画**（`models/deep-sea-adventure/render_teaser.py` `render_vr_scene.py`、`tools/tableduo_figs/`）— 別の private リポジトリ `Research/hand-agent-research` が `tools/figures.py` から `--out` を付けて呼び、論文の図にしている。引数（`--out` `--size` `--samples` `--game`）を変えるときはそちらの `figures/figures.json` も直す。この 2 つの既定の出力先はどちらも `exports/deep-sea/vr-scene.png` で上書きし合うので、`exports/` の画を論文に使わない
- **[settings.json](.claude/settings.json)** — `bypassPermissions`（書き込み前承認なし）
- **[settings.local.json](.claude/settings.local.json)** — ローカル個別 allow リスト
- **[skills/](.claude/skills/)** の `new-model` `build` `print-check` — 旧スラッシュコマンドの本体

汎用 hook（SessionStart 状態注入 / 不可逆操作ガード / Windows エンコーディング修正）とスラッシュコマンド（`/commit`, `/plan`）は `~/.claude/` にグローバル配置済み。

## 共有ハーネス (.agent/)

`.agent/` 配下は他エージェント (Cline / Roo Code) 用の資産だが、**領域別ルールと計画は Claude Code からも参照する**。

### 領域別ルール（該当領域の作業前に読む）

- [model-lab](.agent/rules/model-lab.md) — bpy / Blender 周りの全規約（このファイルの主要部と同期）
- [model-request](.agent/rules/model-request.md) — 印刷して使うモデルの依頼に毎回かかる条件（印刷・組み立て・検証の基準・渡すもの）と依頼文のひな形
- [global](.agent/rules/global.md) — 他エージェント向け汎用規約（参考）

### その他

- **ワークフロー**: `.agent/workflows/` — 他エージェント用（Claude Code と Codex は `.claude/skills/` を使う）
- **計画**: `.agent/plans/` — 実装計画（`YYYY-MM-DD_<slug>.md`）。`/plan <slug>` で作成
- **タスク**: `.agent/tasks/` — チェックリスト

動作モードはグローバル `~/.claude/CLAUDE.md` 参照（書き込み前承認なし、git コミット規約 等）。
