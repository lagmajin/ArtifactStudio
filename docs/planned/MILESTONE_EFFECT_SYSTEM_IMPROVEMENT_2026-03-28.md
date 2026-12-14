# エフェクトシステム改善 Milestone

**最終更新:** 2026-08-15

**作成日:** 2026-03-28
**ステータス:** GPU／CPU effect と stack／preset 基盤、effect-local Rect の共通適用、project／clipboard region 保存は実装済み。Inspector入力・preset serialization・共通 parity・UI統合検証が未完了
**関連コンポーネント:** ArtifactEffect, EffectManager, GPU Pipeline, PropertyEditor

---

## 概要

エフェクトシステムを改善し、GPU 処理の拡充と CPU/GPU パイプラインの統一を実現する。

将来的には、エフェクトをレイヤー全面だけでなく `Rect` / `Mask` などの部分適用に対応させる前提も視野に入れる。
これにより、全体補正と局所補正を同じスタックで扱えるようにする。
mask を切らなくても effect 単体で範囲指定できる導線を先に用意し、局所補正の入口コストを下げる。

---

## 発見された問題点

### ★★★ 問題 1: GPU エフェクトの不足

**場所:** `ArtifactCore/include/Graphics/ComputePipeline.ixx`

**問題:**
- CPU エフェクトのみ実装
- GPU エフェクトが未実装
- 処理が重い

**影響:**
- リアルタイムプレビューが遅い
- 複雑なエフェクトが適用できない

**工数:** 16-20 時間

---

### ★★★ 問題 2: エフェクトスタックの管理不足

**場所:** `Artifact/src/Widgets/ArtifactInspectorWidget.cpp`

**問題:**
- エフェクトの順序変更が困難
- 有効/無効の切り替えがない
- プリセット管理がない

**工数:** 10-14 時間

---

### ★★ 問題 3: エフェクトパラメータの同期不足

**場所:** 全体

**問題:**
- プロパティパネルとの同期が不完全
- キーフレームとの連携がない
- リアルタイム更新が遅い

**工数:** 8-10 時間

---

### ★★ 問題 4: エフェクトの相互運用性

**場所:** 全体

**問題:**
- CPU/GPU エフェクトの混在
- 変換処理のオーバーヘッド
- 品質のばらつき

**工数:** 12-16 時間

---

### ★ 問題 5: エフェクトライブラリの不足

**場所:** 全体

**問題:**
- 基本エフェクトのみ
- カスタムエフェクトの作成が困難
- サードパーティ製エフェクトの読み込みがない

**工数:** 14-18 時間

---

## 優先度別実装計画

### P0（必須）

| 項目 | 工数 | 優先度 |
|------|------|--------|
| **GPU エフェクト実装** | 16-20h | 🔴 高 |
| **エフェクトスタック管理** | 10-14h | 🔴 高 |

### P1（重要）

| 項目 | 工数 | 優先度 |
|------|------|--------|
| **パラメータ同期** | 8-10h | 🟡 中 |
| **CPU/GPU 統一** | 12-16h | 🟡 中 |

### P2（推奨）

| 項目 | 工数 | 優先度 |
|------|------|--------|
| **エフェクトライブラリ** | 14-18h | 🟢 低 |

**合計工数:** 60-78 時間

---

## Phase 構成

### Phase 1: GPU エフェクト実装

- 目的:
  - リアルタイム処理を可能に

- 作業項目:
  - Compute Shader ベースのエフェクト
  - GPU パイプラインの整備
  - メモリ転送の最適化

- 完了条件:
  - Blur, Glow, Color Correction を GPU で処理
  - 60fps でプレビュー

- 実装案:
  ```cpp
  class GPUEffectBlur : public IGPUEffect {
  public:
      GPUEffectBlur() {
          // Compute Shader の作成
          shader_ = createComputeShader(R"(
              RWTexture2D<float4> output : register(u0);
              Texture2D<float4> input : register(t0);
              cbuffer Params : register(b0) {
                  float radius;
                  float2 direction;
              };
              
              [numthreads(16, 16, 1)]
              void main(uint3 dispatchThreadID : SV_DispatchThreadID) {
                  float4 color = float4(0, 0, 0, 0);
                  float totalWeight = 0;
                  
                  for (int i = -radius; i <= radius; i++) {
                      float2 offset = direction * i;
                      float weight = gaussianWeight(i, radius);
                      color += input.Load(int3(dispatchThreadID.xy + offset, 0)) * weight;
                      totalWeight += weight;
                  }
                  
                  output[dispatchThreadID.xy] = color / totalWeight;
              }
          )");
      }
      
      void process(IDeviceContext* ctx, 
                   ITextureView* input, 
                   ITextureView* output) override {
          // パラメータ設定
          shaderResources_->GetVariableByName("radius")->Set(radius_);
          shaderResources_->GetVariableByName("direction")->Set(direction_);
          
          // 実行
          ctx->SetPipelineState(pipelineState_);
          ctx->CommitShaderResources(shaderResources_);
          ctx->Dispatch(computeDimension(width_, height_, 16));
      }
      
  private:
      float gaussianWeight(int x, float radius) {
          float sigma = radius / 3.0f;
          return exp(-(x * x) / (2 * sigma * sigma));
      }
      
      IComputePipelineState* pipelineState_;
      IShaderResourceBinding* shaderResources_;
      float radius_ = 5.0f;
      float2 direction_ = float2(1, 0);
  };
  ```

### Phase 2: エフェクトスタック管理

- 目的:
  - 効率的なエフェクト管理

- 作業項目:
  - ドラッグ＆ドロップで順序変更
  - 有効/無効の切り替え
  - プリセット保存/読み込み

- 完了条件:
  - エフェクトの順序を自由に変更
  - プリセットをワンクリックで適用

- 実装案:
  ```cpp
  class EffectStackWidget : public QWidget {
      Q_OBJECT
      
  public:
      EffectStackWidget(QWidget* parent = nullptr)
          : QWidget(parent) {
          
          auto layout = new QVBoxLayout(this);
          
          // エフェクトリスト
          effectList_ = new QListWidget();
          effectList_->setDragDropMode(QAbstractItemView::InternalMove);
          effectList_->setSelectionMode(
              QAbstractItemView::ExtendedSelection);
          layout->addWidget(effectList_);
          
          // コントロール
          auto controlLayout = new QHBoxLayout();
          
          addBtn_ = new QPushButton("Add Effect");
          controlLayout->addWidget(addBtn_);
          
          removeBtn_ = new QPushButton("Remove");
          controlLayout->addWidget(removeBtn_);
          
          upBtn_ = new QPushButton("↑");
          controlLayout->addWidget(upBtn_);
          
          downBtn_ = new QPushButton("↓");
          controlLayout->addWidget(downBtn_);
          
          enableBtn_ = new QPushButton("Enable");
          enableBtn_->setCheckable(true);
          controlLayout->addWidget(enableBtn_);
          
          layout->addLayout(controlLayout);
          
          // プリセット
          presetCombo_ = new QComboBox();
          layout->addWidget(presetCombo_);
          
          savePresetBtn_ = new QPushButton("Save Preset");
          layout->addWidget(savePresetBtn_);
          
          // シグナル接続
          connect(addBtn_, &QPushButton::clicked,
                  this, &EffectStackWidget::addEffect);
          connect(removeBtn_, &QPushButton::clicked,
                  this, &EffectStackWidget::removeEffect);
          connect(upBtn_, &QPushButton::clicked,
                  this, &EffectStackWidget::moveEffectUp);
          connect(downBtn_, &QPushButton::clicked,
                  this, &EffectStackWidget::moveEffectDown);
          connect(enableBtn_, &QPushButton::toggled,
                  this, &EffectStackWidget::toggleEffect);
          connect(effectList_->model(), 
                  &QAbstractItemModel::rowsMoved,
                  this, &EffectStackWidget::onOrderChanged);
      }
      
      void setLayer(ArtifactLayer* layer) {
          currentLayer_ = layer;
          refreshList();
      }
      
  signals:
      void effectOrderChanged();
      void effectToggled(int index, bool enabled);
      
  private slots:
      void addEffect() {
          // エフェクト選択ダイアログ
          EffectSelectionDialog dialog(this);
          if (dialog.exec() == QDialog::Accepted) {
              auto effect = dialog.selectedEffect();
              currentLayer_->addEffect(effect);
              refreshList();
          }
      }
      
      void removeEffect() {
          auto items = effectList_->selectedItems();
          for (auto item : items) {
              int index = effectList_->row(item);
              currentLayer_->removeEffect(index);
          }
          refreshList();
      }
      
      void moveEffectUp() {
          int index = effectList_->currentRow();
          if (index > 0) {
              currentLayer_->moveEffect(index, index - 1);
              refreshList();
          }
      }
      
      void moveEffectDown() {
          int index = effectList_->currentRow();
          if (index >= 0 && index < effectList_->count() - 1) {
              currentLayer_->moveEffect(index, index + 1);
              refreshList();
          }
      }
      
      void refreshList() {
          effectList_->clear();
          
          if (!currentLayer_) return;
          
          for (const auto& effect : currentLayer_->effects()) {
              auto item = new QListWidgetItem(effect->name());
              item->setFlags(item->flags() | Qt::ItemIsEditable);
              item->setCheckState(
                  effect->isEnabled() ? 
                  Qt::Checked : Qt::Unchecked);
              effectList_->addItem(item);
          }
      }
      
  private:
      QListWidget* effectList_;
      QPushButton *addBtn_, *removeBtn_, *upBtn_, *downBtn_, *enableBtn_;
      QComboBox* presetCombo_;
      QPushButton* savePresetBtn_;
      ArtifactLayer* currentLayer_ = nullptr;
  };
  ```

### Phase 3: パラメータ同期

- 目的:
  - リアルタイムでのパラメータ調整

- 作業項目:
  - プロパティパネルとの連携
  - キーフレームとの同期
  - プレビューの即時更新

- 完了条件:
  - パラメータ変更が即座に反映
  - キーフレームと連動

### Phase 4: CPU/GPU 統一

- 目的:
  - 透過的な切り替え

- 作業項目:
  - 共通インターフェース
  - 自動切り替え
  - 品質の統一

- 完了条件:
  - CPU/GPU を意識せずに使用
  - 性能に応じて自動切り替え

### Phase 5: エフェクトライブラリ

- 目的:
  - 豊富なエフェクト

- 作業項目:
  - 基本エフェクトの拡充
  - カスタムエフェクト作成 API
  - サードパーティ製エフェクトの読み込み

- 完了条件:
  - 50+ のエフェクト
  - カスタムエフェクトを作成可能

### Phase 6: Partial Application

- 目的:
  - エフェクトの適用範囲をレイヤー全面以外にも広げる
  - `Rect` / `Mask` ベースの局所適用を扱えるようにする

- 作業項目:
  - effect context に region / matte / mask を持たせる
  - `Rect` と `Mask` の適用範囲モデルを分離する
  - global effect と local effect の優先順位を決める
  - UI に「どの範囲へ効いているか」を見せる
  - mask なしの簡易 region 指定から開始できる導線を追加する

- 完了条件:
  - 少なくとも `Rect` と `Mask` の部分適用が同じスタックで扱える
  - 全体適用と局所適用の差が UI で分かる
  - 将来の `Shape` / `Track Matte` 系に拡張できる
  - mask を切らずに effect 単体で範囲指定できる

---

## 技術的課題

### 1. GPU メモリ管理

**課題:**
- テクスチャの転送コスト

**解決案:**
- VRAM 上の処理
- 最小限の転送
- ピン留めメモリ

### 2. 品質の統一

**課題:**
- CPU/GPU で結果が異なる

**解決案:**
- 参照実装の定義
- 許容誤差の設定
- テストスイート

### 3. 互換性

**課題:**
- 旧プロジェクトとの互換性

**解決案:**
- 後方互換性の維持
- 変換ツール
- 段階的な移行

---

## 期待される効果

### 性能向上

| 指標 | 現在 | 改善後 | 向上率 |
|------|------|--------|--------|
| **Blur エフェクト** | 500ms | 16ms | -97% |
| **Glow エフェクト** | 800ms | 16ms | -98% |
| **Color Correction** | 300ms | 16ms | -95% |

### ユーザー体験

- リアルタイムプレビュー
- 複雑なエフェクトも軽快
- 直感的なエフェクト管理

---

## 関連ドキュメント

- `docs/archived/MILESTONE_GPU_EFFECT_PARITY_2026-03-27.md` - GPU エフェクト対等
- `docs/archived/MILESTONE_COLOR_CORRECTION_2026-03-27.md` - カラーコレクション
- `docs/planned/MILESTONE_PLUGIN_SYSTEM_2026-03-28.md` - プラグインシステム

---

## 実装順序の推奨

1. **Phase 1: GPU エフェクト** - 性能向上
2. **Phase 2: エフェクトスタック** - 使いやすさ
3. **Phase 3: パラメータ同期** - 統合
4. **Phase 4: CPU/GPU 統一** - 透過化
5. **Phase 5: エフェクトライブラリ** - 拡充

---

**文書終了**

---

## Static audit follow-up (2026-07-25)

現行の effect base、GPU/CPU implementation、preset、property/serialization、Inspector/Service 経路を確認した。本文作成時の「GPU エフェクト未実装」「基本エフェクトのみ」という前提は古くなっているが、全体の統合完了までは確認できない。

| 領域 | 現行確認 | 判定 |
|---|---|---|
| GPU effects | Blur、Glow/Color Correction 系を含む多数の effect に CPU/GPU implementation と compute mode がある | 実装済み（範囲限定） |
| Effect stack | effect の追加・削除・property 編集・serialization と Inspector の effect surface がある | 部分実装 |
| order / enable | stack 操作と enabled state の一部はあるが、全 effect の drag reorder / enable UI の一貫性は未確認 | 部分実装・未確認 |
| parameter sync | editable property、animation 対応、EffectService/Web bridge の set property がある | 部分〜実装済み |
| CPU/GPU fallback | CPU/GPU impl の併記と compute mode はあるが、全 effect の parity・fallback policy は未検証 | 部分実装 |
| preset/library | `ArtifactEffectPreset` と collection の JSON save/load、default preset 経路がある | 基盤実装済み |
| partial application | mask/rect 単体適用を共通 effect contract として完了した証拠は未確認 | 未完了 |

**判定**: GPU effect と preset 基盤は大きく進展している。残課題は effect stack の一貫した順序・enable・preset UX、CPU/GPU parity、partial application の共通化。旧「GPU 未実装」記述は現行状態に合わせて更新が必要。

## Static audit follow-up (2026-08-15)

- `ArtifactEffectService` に effect の生成、追加／削除、enable、移動、複製、property 更新、preset 保存／読込の API があり、Inspector／composition effect 経路にも接続している。
- Blur、Color Correction、Distortion 等に CPU／GPU implementation を持つ effect が多数あり、作成時の「GPU effect 未実装」という前提は現状には適用しない。
- ただし、全 effect の compute mode／fallback／画質 parity が共通契約で保証されている証拠、rect／mask の部分適用を共通 stack contract として扱う証拠、全 surface での drag reorder／preset UX は確認できない。
- 実効性能、CPU／GPU pixel parity、partial effect の runtime 挙動は未検証。ビルド／テストは実行していない。

判定: **Effect の生成・管理・GPU／CPU基盤・preset は実装済み。共通実行契約、partial application、parity／性能検証は pending。**

## Update 2026-08-15

`ArtifactEffectService` の生成・追加／削除・enable・移動・複製・property更新・preset保存／読込、Inspector／composition effect経路、Blur／Color Correction／Distortion等のCPU／GPU実装を現行コードで確認した。作成時の「GPU effect未実装」「基本effectのみ」という前提は現状には適用しない。

未完了・未確認なのは、全effectのcompute mode／fallback／画質parityの共通契約、rect／maskのpartial application、全surfaceのdrag reorder／preset UX、実効性能、CPU／GPU pixel parity、partial effectのruntime挙動である。

## Update 2026-08-15 — Partial Application 実装

`ArtifactAbstractEffect` に effect-local な `QRectF` region 契約を追加した。region は source surface の pixel 座標で保持し、`applyConfigured()` の共通 blending 段階で effect 結果と元画像を矩形内だけ合成する。既存の primary mask／effect mask images は同じ段階で併用できるため、Rect と Mask を同一 effect stack 上で扱える基礎ができた。無効・不正な矩形は自動的に解除し、既存 effect の既定動作は変わらない。

Inspector の矩形入力導線、region の project／preset serialization、tracked／shape／matte への拡張、preview／render／solo の runtime parity は未完了または未検証。

## Update 2026-08-15 — Composition Final Effect 監査

`ArtifactAbstractComposition` は composition-owned effect stack を保持し、`Artifact.Render.CompositionViewDrawing` の `applyCompositionFinalEffectsToBuffer()` が layer 合成後の buffer に Rasterizer effect を順番どおり一度だけ適用する。Preview／Composition Editor、Render Queue の各出力経路、thumbnail はこの final-effect helper を呼び出しているため、M-FX-8 の基本実行経路は実装済みと判定する。

残課題は final effect 専用の Inspector／before-after UI、GPU resource chain の恒常利用、effect stack と composition final stack の責務表示、render output との parity／runtime受入れである。
