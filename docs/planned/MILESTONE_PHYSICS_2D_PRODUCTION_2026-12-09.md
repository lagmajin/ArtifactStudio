# コンポジションの2D剛体物理

**最終更新:** 2026-12-11
**ステータス:** In Progress

## 進捗

- 2026-12-10: 2D rigid snapshotは巻き戻し時の表示用として扱い、復元点から前進を再開する最初の評価ではコンポジション範囲開始から直前フレームまで剛体シミュレーションを再構築してから進める。snapshotに含まれないBox2Dの接触solver状態を復元したつもりで継続しない。sidecarには接触イベントのphase・順序付きlayer identityを反映する64-bit rolling fingerprintと累積件数を保持し、旧sidecarでは両項目の欠落を許容する。床と上下2体のDynamic bodyを使い、直接forward seek・逐次評価・キャッシュ巻き戻し後の再生について、各frameの全body snapshotとframe 12時点のlive worldを比較するComposition契約を追加した。接触イベントfingerprintもframe列で比較する。テストは未ビルド・未実行で合否未確認。fingerprintは衝突しうるため、生イベント列の保存や異なるビルド間の一致を保証しない。
- 2026-12-10: 剛体Windを同じレイヤーが所有する全Dynamic bodyへ1フレーム一度ずつ適用するよう修正した。従来は風を適用した最初のbodyを見つけるとtransformを返していたため、同一レイヤーの追加body・cloneへ風が届かなかった。剛体transformは従来どおり先頭bodyから取得し、Wind適用中もbody配列を追加取得しない。Live Fieldのweightは有限値を0〜1に制限する。Artifactは既存の`x64-Debug-Agent` build treeでビルド成功。風を使う複数body fixtureでの実行確認は未実施。
- 2026-12-10: Composition Settingsにコンポジション単位の2D重力X/Y（px/s²）を追加し、既定値`(0, 980)`、Composition JSONへの保存、Bake sidecarとの設定一致検証を実装した。重力変更時は開始フレームから再生ヘッドまで剛体履歴を再計算する。Artifactを既存のNinja/MSVC Debug build treeでビルドし、hidden VPでfixtureを開いて設定欄`(0, 490)`とPhysics Worldの重力`(0, 490)`を確認した。重力490のHinged Doorをframe 0〜120で逐次評価・キャプチャし、frame 30のドア角0.633 rad、frame 60で1.938 rad、frame 120で2.907 rad、落下箱Y=468.55を記録した。121 PNGから60 fps・121 frame・2.0167秒のH.264 Constrained Baseline/`yuv420p` MP4とアニメーションGIFを生成した。証跡はGit対象外の`captures/physics2d-vp-20261210/gravity-clean-vp-frames/`と同階層の`physics2d-gravity-490-hinged-vp.mp4`、`physics2d-gravity-490-hinged-preview.gif`にある。あわせて、GUI起動引数から`.artifact`/`.artifact.json`を収集する既存処理が未使用でプロジェクト未読込になる問題を修正し、`--lang`の後に指定したfixtureもhidden起動で開くようにした。保存後の再読込とBake sidecarの設定一致・不一致は未確認。
- 2026-12-09: Windows `x64-Debug-Agent` の Artifact をビルドし、UIを表示しないVP実行で剛体落下・床衝突・ヒンジ回転を確認した。Drop and Stack は静的3・動的6 body、重力Y=980で、frame 0〜120の逐次評価後に全6 bodyが床上に残り、代表bodyはframe 40〜120でY≈463に安定した。Hinged Door はframe 0〜120でドア角度が最大約3.04 radまで変化し、落下箱も床上で停止した。動画と状態記録はローカルの `captures/physics2d-vp-20261210/` に保存（Git対象外）。この実行で元のDrop and Stack fixtureの床がX=480から始まり左側bodyを受け止めない配置も判明したため、fixtureの床をX=60へ修正した。逆向きseek、プロパティ変更、保存再読込、Bake/Undoを含む受入は未確認。
- 前向きシークは中間フレームを省略せず、合成・書き出し共通の `goToFrame()` / `setFramePosition()` 経路で順に評価する。後ろ向きシークではキャッシュ姿勢を表示に使い、最初の前進時にコンポジション範囲開始から直前フレームまで剛体ワールドを再構築する。接触solver内部状態はsnapshotで復元できないため、途中状態からそのまま継続しない。sidecarは剛体姿勢、ジョイント署名・アンカー・破断状態、接触イベントfingerprintと件数を保持する。
- この変更のビルド、実行時シーク比較、長距離シークの所要時間は未確認。シミュレーション開始点の編集UIは追加済みだが、保存再読込と開始点をまたぐplayback/seekの受入は未完了。Bake後のキー編集・Undo受入も未完了。
- Composition側の剛体sidecarは `maxCachedFrames` 容量の `ArtifactArray` min-heapへ変更し、フレームごとの木node確保と満杯時の全件最小値走査をなくした。frame順が疎なsidecarも最小frame追い出しを維持する。Joint署名・破断・anchorを各entry内の `ArtifactArray` へ移し、layer数に応じた容量をキャッシュ準備時に確保してentry更新で再利用する。Core `Physics2D::snapshot()` のbody配列作成とsnapshot時のlayer全体走査は残る。割当て数・frame time・長尺キャッシュ量は未計測であり、制作向け性能の受入前に残る確保の再利用可否を検討し、最大layer/body数で計測する。
- `component.collision.bodyType` をComponentsに整数・段階キーとして公開し、キー／expressionの保存と復元、固定ステップでのモード切替を追加した。Static/KinematicからDynamicへ移る際は直前の編集姿勢差分を初速・角速度へ引き継ぎ、Kinematicは次フレームへの編集姿勢差分を速度としてBox2Dへ渡す。負の開始フレームでも前フレームが存在すれば速度を引き継ぐ。body一覧のコピーはmode評価passで一度にまとめた。ビルド、実行時の連続再生・直接seek・保存再読込での挙動は未検証。
- Componentsに剛体の質量・回転慣性スケール・表面摩擦・回転固定を追加した。形状由来の慣性を維持しながらBox2Dの質量データへ質量と慣性スケールを設定し、円・矩形・凸ポリゴンへ摩擦と反発を渡す。値はコンポーネント設定とレイヤーJSONへ保存される。ビルドと既定値での剛体シミュレーションは確認したが、各パラメータの変更、Components UI表示、保存再読込は未確認。
- Composition Settingsにコンポジション範囲・ワークエリアとは独立した2D Physics Simulation Start Frameを追加し、Composition JSONへ保存する。開始前は2D剛体bodyを作成・積分せず編集姿勢を返す。開始前へ戻った際に空のworld objectが残る場合は再利用し、前向き再生は開始境界で剛体を初期化・キャッシュしてから積分する。設定した開始点が現在の再生ヘッドより前なら、再生ヘッドを開始点へ戻して履歴を再計算する。未キャッシュの後ろ向きseekはコンポジション範囲開始から他の剛体ソルバーも含めて再評価し、指定開始フレームより前の2D物理を停止する。永続Bake sidecarにも開始フレームを記録し、一致しない場合は剛体履歴だけでなく、接触・破壊・粒子状態を含むsidecar全体を拒否して再評価する。保存再読込、開始点前後のseek/playback、他ソルバーとの共存は未検証。
- Animationメニューに2D剛体Bakeを追加し、連続したキャッシュ範囲からPosition X/Yと2D Rotationのキーを作る。レイヤー選択がある場合は選択中の非Static bodyに限定し、未選択ならコンポジション内の非Static bodyを一括Bakeする。部分選択では他の相互作用bodyがライブのまま残り動きが変わる可能性をプレビューへ表示する。範囲内の既存キー数と解除される接続ジョイント数を確認するプレビューを挟み、区間外キーを維持し、キー置換とBake対象へ接続するjoint ownerを含む衝突／ジョイントの無効化を1つのMacro Undoへまとめた。確認ダイアログ中にComposition authoring revisionが変わった場合は適用を拒否する。クローン剛体、空間ベジェPositionトラック、物理・オーバーレイ・Variant制御のある親、非可逆な親変換、非一様またはBake範囲中に変化する親scale、せん断・perspective、modifier、layout、式、envelope、override、animation layer、Bake対象または親に作用するComposition Transform Fieldは現在拒否する。親変換を逆変換してレイヤー空間へ戻す計算は実装したが、既存transform channelへ適用した後の姿勢一致、Undo／Redo、保存再読込は未検証。ビルド・テストは未実施。

## 制作シナリオ

文字をキーフレームで飛ばし、指定フレームで物理へ引き渡す。文字が床で跳ねて積み上がる結果を、任意の時刻から確認できる。気に入った動きをPosition・RotationへBakeし、着地を手で直す。

既存の[レイヤー物理計画](MILESTONE_LAYER_PHYSICS_COMPONENT_2026-06-13.md)と[コライダー編集計画](MILESTONE_2D_COLLIDER_VIEWPORT_EDIT_2026-09-19.md)を制作フローとしてつなぐ。剛体、衝突、拘束は既存Box2Dを継続利用する。Coreには別用途の自前実装としてVerletソフトボディ、格子流体、MPMもある。

## 1. 同じ時刻に同じ結果を返す

- ワールドはコンポジション単位。プリコンポ内部は独立に評価する。Coreがワールドと固定刻みを所有し、Compositionは編集値を供給する。Viewportと書き出しは同じ姿勢評価を使う。
- 初版はコンポジションの各フレームを固定ステップとし、刻み秒数をFPSの逆数で求める。連続再生と前向きシークは中間フレームを省略せず同じ順序で評価する。異なるコンポジションFPS間で同じ軌道を求めるサブフレーム物理は後段の仕様とする。
- プレビュー、直接シーク、書き出しの基準は、明示されたシミュレーション開始点から同じ順序で剛体とジョイントを生成し、各ステップで同じ入力を適用すること。開始前は編集姿勢を返す。開始点はワークエリアや書き出しの開始位置から独立させる。
- 既存の剛体フレームキャッシュは表示用の姿勢として扱う。履歴がない場合は開始点から再計算する。途中状態から再開する最適化は、接触・ジョイント・sleep・破断の再現を確認してから採用する。
- 既存キャッシュの既定上限は480フレーム。後ろ向きの未キャッシュseekはコンポジションの開始フレームで剛体世界を再構築し、各中間フレームを順に再評価する。開始フレームより前は編集姿勢へ戻す。キャッシュから外れた位置へ戻る場合も、開始点からの再計算になる。
- キャッシュはコンポジション、物理入力のrevision、評価時刻で識別する。衝突形状、親変換、駆動カーブなどが変わったら、初版ではワールド全体を無効化する。計算中に編集された場合は古いrevisionの結果を採用しない。
- 実装の起点は `ArtifactAbstractComposition.cpp` の剛体シーク・キャッシュ処理と、Coreの `PhysicsSystem.cppm` / `Physics2D.cpp`。既存の書き出し経路が同じ `goToFrame()` を使うことを確認済み。

## 2. キーフレームと物理をつなぐ

- Staticは固定の衝突形状、Kinematicは編集カーブで動く衝突形状、Dynamicは物理で動く。引き渡しはタイムライン上の時刻で指定し、その時刻以降の最初の固定ステップで適用する。初速と角速度には切り替え前の編集姿勢の差分を使う。角度の折り返しは連続角として扱う。
- 重力とpx/物理単位の尺度はコンポジションで管理する。レイヤー別の摩擦、反発、減衰、重力倍率はComponentsで編集し、Viewportの既存モードでBox/Circle/凸Polygonとジョイントアンカーを調整する。親の非一様スケールでせん断が生じる場合は、形状変換を検証するまで対応範囲を明示する。

## 3. 確定して再編集する

- 相互作用する剛体群をまとめて選び、指定区間の評価結果をPosition・RotationへBakeする。区間外のキーを維持し、区間内のライブ物理を解除する。既存キーの置換を確定前に表示し、一回のUndoでキーと物理設定を復元する。
- Bakeは編集できるコンポジションフレーム単位の結果。ステップ間の衝突を含むレンダー結果を確定する用途には、別途サブフレーム評価を保持する。
- Bakeの入力は、現在のauthoring revisionと一致する連続した2D rigid frame snapshot。snapshotは各bodyのcomposition-space位置・角度を持つ。layer collision local bounds centerをbody poseへ写し、現在のglobal transformが同じcenterを写す点を基準に目標global transformを構成する。
- 2D階層は `local * parentGlobal` の順で合成する。目標local transformは `desiredGlobal * inverse(parentGlobal)` から求める。親変換が非可逆、非一様scale・せん断・perspectiveを持つ、またはBake範囲中にscaleが変化する場合は、Position/Rotation channelだけでは形状を保てないためBakeを拒否する。modifier・layout・式など結果を既存channelで再現できない場合も同様とする。親なしlayerはidentityを使う。
- Bakeは選択対象すべての既存Position/Rotation keyframe配列と物理設定を先に保存し、区間内の整数コンポジションframeにlinear keyを作る。区間外keyは保持し、区間内に既存keyがあれば置換内容をpreviewへ提示する。適用と物理解除は一つのUndo transactionにまとめ、失敗・cancelでは変更前の配列と設定を保つ。
- 相互作用したdynamic bodyを一部だけBakeすると、残したlive bodyとの接触関係が変わる。現実装はレイヤー選択があれば選択中のbodyだけを対象にし、未選択なら全bodyを対象にする。部分選択時は、残ったlive bodyとの相互作用が変わる可能性を適用前に明示する。

## 受入順序

1. 開始フレームより前に、Viewport描画・任意フレームのtransform評価・Collision/Joint設定変更を行ってもComposition剛体bodyが生成・積分されず、編集姿勢が維持されることを確認する。床・三つ以上の剛体・駆動ジョイントを含むシーンでは、連続再生、逆向きスクラブ、キャッシュ消去後の直接シーク、書き出し相当の順序を比較する。同一ビルドと入力で姿勢、接触イベント、破断状態が一致することを確認する。異なるCPUやビルド間のビット一致は別契約とする。
2. 23.976/29.97/60 fpsと途中開始の書き出しで時刻のずれがないこと、負のコンポジション開始フレームを含む範囲でDynamicへの切替速度が正しいこと、駆動カーブを編集した後に旧結果を表示しないこと、物理への切り替えで位置や角度が飛ばないことを確認する。
3. Bake前後のフレーム姿勢、区間外のキー、Undo、保存と再読込を確認する。[既存のヘッドレス2D物理確認](../../tests/physics2d_visual/README.md)はCoreの剛体崩壊・ジョイント動作を画像から検査する。Composition向け[`CompositionPhysics2DContractTest`](../../tests/Artifact/CompositionPhysics2DContractTest.cpp)には、開始前のCollision/Joint設定とtransform参照でbodyを作らず開始フレームで生成する状態契約、負の構図フレームでStaticからDynamicへ移る際の線速度・最短角度差による角速度handoff契約、床と2体のDynamic bodyによる直接forward seek・逐次評価・キャッシュrewind/replayの全body snapshot列およびlive world比較、順序付き接触イベントfingerprint・件数の一致、連続rigid snapshot範囲だけをBake適格とし開始前と欠落frameを拒否して範囲内キャッシュを復元できる契約、負のフレーム範囲におけるSimulation Start FrameのComposition JSON往復契約、sidecarの有効import後に開始点を変えると旧sidecarを拒否する契約を追加した。未開始frameを含むsidecarは拒否され、拒否時に既存キャッシュを維持する契約も加えた。Undo公開コマンドの契約では、合成keyframeとCollision/Joint解除を一つのmacroで適用し、区間外key維持・Undo・Redoを確認する。全項目は未ビルド・未実行で合否未確認。ジョイント破断latchを含む複数bodyの契約、cache invalidation後の比較、実rigid snapshotからのBake数値一致、不正anchor sidecarの拒否契約は未確認であり、追加後に[PNG連番からのレビュー動画](../../tools/TEST_VIDEO_CAPTURE.md)も目視確認に使う。
