# コンポジションの2D剛体物理

**最終更新:** 2026-12-12
**ステータス:** In Progress

## 進捗

- 2026-12-12: Composition統合シナリオに静的アンカー付きヒンジパネルを追加し、実回転、支点ドリフト、Bake／Undo／Redoのジョイント状態、Bake再読込後の姿勢・画像を検証するよう拡張した。初期アンカーはレイヤーboundsとglobal transformから一致させる。現行fixture実行で回転は確認できたが、初期支点が17.6 pxずれていることも見つかったため配置計算を修正した。修正後の再ビルドは、作業ツリーにある既存`ArtifactCompositionMenu.cpp`の`resolveIconPath`未宣言と`ArtifactCompositionMenuSettings.cpp`の`currentDCCTheme`未宣言でArtifact runtimeが失敗し、今回のテストを再実行できていない。修正後シナリオは未検証。

- 2026-12-12追記: `x64-Debug-Tests-MSVC` で不正アンカーを含むComposition契約7件とCPU Render Queueのキャプチャが通過した。赤い剛体の重心Yはフレーム1の40.5 pxからフレーム12の119.5 pxに移動し、フレーム12の連番と単独出力は全画素が一致した。320×180のPNG 13枚は `out/build/x64-Debug-Agent/artifacts/physics2d/physics2d-BPYLAR/` に保存した。Render Queueでは、浮動小数点出力が実際に設定された場合のみ、その画像を通常の出力より優先するよう修正した。

- 2026-12-12: 共有Clang 24テストツリーの既存バイナリで、Coreの破片落下・堆積とHinge／Wheel／Weldをヘッドレス撮影した。2ケースと画像判定10項目が通過。破片の重心Yは57.44、89.55、135.77、138.96 pxと推移し、Weldの重心は全4フレームで同じだった。PNGと判定JSONはローカルの `output/physics2d-visual/run-20261212T015715.749257Z/` に保存した。Composition側は不正アンカーを含むsidecarの拒否とキャッシュ保持の契約を追加済みで、ビルド・実行とCompositionのキャプチャは未実施。

- 2026-12-10: 2D rigid snapshotは巻き戻し時の表示用として扱い、復元点から前進を再開する最初の評価ではコンポジション範囲開始から直前フレームまで剛体シミュレーションを再構築してから進める。snapshotに含まれないBox2Dの接触solver状態を復元したつもりで継続しない。sidecarには接触イベントのphase・順序付きlayer identityを反映する64-bit rolling fingerprintと累積件数を保持し、旧sidecarでは両項目の欠落を許容する。床と上下2体のDynamic bodyを使い、直接forward seek・逐次評価・キャッシュ巻き戻し後の再生について、各frameの全body snapshotとframe 12時点のlive worldを比較するComposition契約を追加した。接触イベントfingerprintもframe列で比較する。テストは未ビルド・未実行で合否未確認。fingerprintは衝突しうるため、生イベント列の保存や異なるビルド間の一致を保証しない。
- 2026-12-10: 2D剛体のPhysics groupにImpulse X/Yのanimatable propertyを追加した。固定ステップが同じframeのキー値だけを読み、Dynamic bodyとcloneへworld-space one-shot impulseを適用する。片方の軸にキーがなければ0として扱う。キー値取得はCoreのソート済みtrackをbinary searchし、frameごとのキー配列複製を避ける。authoring値と曲線を`physics` JSONへ保存し、変更は既存layer mutation経路で剛体履歴を無効化する。保存往復・再生順序・viewport結果は静的確認のみで未検証。
- 2026-12-10: Components dockの`inspectorComponentsSurface`にBox/Circle collider編集ボタンを追加した。Collision有効な2D Box/Circleのみ表示し、MainWindowの直接callbackはInspectorとViewportのcomposition/layer選択が一致し、controllerの編集条件も満たした場合に既存Collider Edit modalへ入る。Qt signal/slot配線は追加していない。build・選択同期・実機確認は未実施。
- 2026-12-10: Composition ViewportにBox/Circle Collider Edit modalを追加した。選択中の表示・有効な2Dレイヤーから既存context menuで入り、辺・角・中心／半径ハンドルをlocal座標で操作する。drag previewはDTO内に留め、releaseの一括setterと専用Undo commandで一度だけ物理同期する。Auto Bounds/Polygonは直接編集せず、Escでpreviewを破棄する。readoutは96文字の予約領域と固定配列で値変更時だけ更新し、overlayで再利用する。signal/slot配線は追加していない。build・Undo・実機Viewport確認と描画内部の割当て計測は未完了。
- 2026-12-10: RigidBody2DのWind適用をTransform取得関数からCompositionの各Box2D固定ステップ直前へ移した。表示や任意フレームTransform照会がphysics worldを変更しないようにし、Wind対象layerがあるstepだけ読み取り専用`getBodiesView()`を一度走査してcloneを含む各Dynamic bodyへ既存のLive Field weight付きforce/torqueを加える。body一覧のコピーと評価順依存の副作用を除いたが、シーク／再生一致と実行時間は未確認。
- 2026-12-10: Bake sidecarのjoint署名／anchorでJSON型、4値、有限値、float表現可能範囲を検証し、trim後に同じlayer IDへなる重複キーも拒否する。不正型や有限でもfloatに収まらないanchor値を空arrayへ暗黙変換して受理する穴を閉じた。追加の契約テスト、sidecar往復、ビルド確認は未実施。
- 2026-12-10: 2D Collision LayerをCategory 0〜15の選択式にした。Composition内でCollisionが有効な2Dレイヤーがそのカテゴリを単独使用する場合、選択肢にレイヤー名を表示し、共有カテゴリは使用レイヤー数、未使用カテゴリは番号を表示する。保存値とBox2D filterは変更しない。property editorでの描画と実際の接触確認は未実施。
- 2026-12-10: Collision Maskを16-bit数値入力からカテゴリtoggle menuへ変更した。選択categoryは通常のmask integerとしてcommitするため既存Undo／serialization／Box2D filter経路を再利用する。menuは上記のレイヤー名付きカテゴリを使い、個別切替、Select all、Clear allを用意した。UI操作、Undo、接触挙動は未確認。
- 2026-12-10: Coreの`canRestoreSnapshot()`で重力・位置・角度・速度の有限値とRigidBody typeを、world変更前に検証するようにした。直接渡された不正snapshotも部分適用されない。ビルドと契約確認は未実施。
- 2026-12-10: `evaluateJointConstraints()`でbody type同期のために取得済みのworld body一覧をstale body掃除にも再利用し、同じtickでの2回目の全一覧コピーを除去した。削除対象は共有一覧からも取り除いて後続検索の整合性を保つ。割当て・frame timeの計測とビルド確認は未実施。
- 2026-12-10: Box2D snapshotがcontact/joint warm-start内部状態を保持しないため、rigid-only checkpoint復元後の積分継続を避ける。次frameが同revisionのrigid-only履歴にあれば保存姿勢を表示用に復元し、履歴外へ進む場合は範囲開始からrigid worldを再構築して中間frameを積分する。rigid-only適格性をpersistent sidecarにも保存し、未指定の旧sidecarとmixed-solver checkpointは通常のrewind復元で使わず開始点から再評価する。warm-startを含むseek/再生一致は未ビルド・未実機確認。
- 2026-12-10: Physics2Dのcontact eventから所有layerを解決するたびbody一覧を線形検索していた処理を、Box2D body user dataに登録した安定wrapper pointerの参照へ変更した。body生成7経路で登録し、Physics2D管理外body・無効shape/body・proxy cloneは引き続きlayer ownerなしとして除外する。イベント数×body数の検索を避ける構造にしたが、計測・ビルド・衝突ランタイム確認は未実施。
- 2026-12-10: Compositionの2D rigid-only checkpoint適格性判定で、Crowd状態と他ソルバー状態を調べるため同じlayer一覧をフレームごとに2回走査していた処理を、短絡評価する単一走査へまとめた。履歴snapshotはseek/Bake用に各frameを保持するため変更せず、計測・ビルド・再生確認は未実施。
- 2026-12-10: CoreのBox2D shape ID用一時領域を、Collision Filter、collider LODの簡略化・復元経路で`std::vector`から`ArtifactArray`へ統一した。shape count分を事前確保してBox2Dへ渡し、Collision Filter更新は設定変更時だけの経路なのでフレーム処理には入らない。ビルドは未確認。
- 2026-12-10: PhysicsとComponentsの両面が共有する物理property cacheについて、display labelとpriorityを統一し、2D CollisionのMass、Friction、Inertia、Fixed Rotation、Shape、Body Type、Jointの型・target・anchor・spring・limit・motor・break各setterと、Physics groupのstiffness、damping、follow-through、Gravity、restitution、Wind、Wiggle設定setterから値を書き戻すようにした。両面のどちらを先に構築しても表示が入れ替わらず、setter後のUndo比較でも値が同期するようにした。ビルド・Undo・UI描画は未確認。
- 2026-12-10: 2D Rigid BodyのCollision Filteringに、他レイヤー衝突、同一レイヤー自己衝突、category 0〜15、16-bit maskを追加した。Box2D fixture filterを既存bodyへ適用し、Component clone衝突には相互category/maskを適用する。Clone同士はSelf Collisionと自レイヤーのmask bitの両方が有効な場合に衝突し、他レイヤー衝突のチェックは別レイヤーとの接触だけを制御する。Components面のCollider groupに既存`component.collision.shape`経路を使った形状指定を追加し、0=Auto、1=Rectangle、2=Circle、3=Polygonを選べるようにした。フィルターと形状値をComponents property、レイヤーJSON、builtin Collision descriptor snapshotへ保存する。ビルド、Undo、保存再読込、複数カテゴリを使う衝突は未確認。
- 2026-12-10: Rigid Body 2D Components groupに、既存の物理routeを使ってRestitution、Air Drag、Angular Drag、Gravity Scaleを追加し、Mass、Rotational Inertia、Surface Friction、Fixed Rotationと同じ面で編集できるようにした。Composition gravity自体はComposition Settingsの値を使い、Gravity Scaleはレイヤーごとの倍率として表示する。表示・値変更後の再計算・保存再読込は未確認。
- 2026-12-10: Component runtime snapshotをComponent評価後の同じフレーム番号で保存する。従来は次フレームの評価開始時に前フレーム番号で保存しており、剛体の直接seekで衝突破砕を戻すと状態がずれる可能性があった。Crowd/Collisionを使わないFracture/Particle Emitterレイヤーも状態スナップショットへ含め、既存の120件・64 MiB上限を維持する。対象frameのComponent snapshotがないseekは剛体を開始点から再生してfracture/emitter stateを作り直し、評価時のリセットで消さない。前向きの複数frame移動と巻き戻し再生では中間frameごとにレイヤー時刻も進める。ビルド、直接seek、Bake/sidecar再読込の確認は未実施。
- 2026-12-10: Compositionの2D剛体Hitイベントから、各固定ステップでレイヤーごとに最大衝突速度と対応する接触点を一度だけFractureへ渡す。接触点をレイヤーlocalへ変換し、破砕形状・破片初速・particle位置に使う。`fracture.impactSensitivity`を速度へ反映し、生成したshardの重心・初速・角速度をgeometry結果から初期化する。接触点はcomponent runtime snapshotへ保存し、復元後に決定的な破砕geometryを遅延再生成する。新しいevent配線は追加していない。ビルド・接触破砕の表示・seek/保存再読込の再現は未確認。
- 2026-12-10: Motion Path overlayで未BakeのDynamic/Kinematic 2Dレイヤーの過去最大96フレーム＋現在フレームを表示する。中心の点・線に加えてAUTO/矩形/円コライダーの薄いゴースト輪郭を最大7姿勢描く。PhysicsSystemからbody indexを一度解決し、保持中のframe cacheを一度走査して固定長配列へ姿勢をコピーするため、全sidecar履歴や一時コンテナは作らない。表示履歴は設定済みcache容量にも合わせ、開始フレーム前、Static body、未キャッシュframeは軌跡に含めない。PolygonはBox2Dの実効凸ハルが単一輪郭として取得できる場合に表示する。描画確認・seekや履歴欠落時の見え方・性能は未確認。
- 2026-12-10: Composition Viewportの既存Bounding Box表示モードで、非選択の可視2DレイヤーにもAUTO/矩形/円Collider輪郭を表示する。選択レイヤーは通常の選択オーバーレイに任せ、Layer Render Filterと可視・active状態を尊重する。Polygon一括表示は初期実装では対象外だったが、後続でBox2D生成時に保持した実効凸ハルから単一Polygonの輪郭も表示する。元輪郭を描画フレームに展開しない。新しいイベント配線やレンダー出力への変更はない。ビルド・描画確認は未実施。
- 2026-12-10: Composition ViewportのCollider輪郭は、シミュレーション開始後に剛体の現在姿勢を使うよう修正した。従来のフレーム評価transformはキー編集用の著者姿勢であり、落下・回転後のbodyと輪郭がずれる。物理worldのレイヤーbodyを全配列コピーせず検索するCore APIを追加し、通常の物理transform評価でも`getBodies()`の一時配列を避ける。Windが有効なフレームの全所有body走査は維持。ビルド・Viewport確認は未実施。
- 2026-12-10: Motion PathのPolygon ghostとBounding Box表示中のPolygon collider overlayを追加した。レイヤー形状の全頂点を毎フレーム展開せず、Box2D生成時に確定した実効凸ハルを剛体へ固定長8頂点で保持し、最大7姿勢のghostと現在姿勢のoverlayに使う。Physics LODで単一Polygonを矩形近似する期間は表示ハルもその矩形へ更新し、複数Polygonを単一輪郭で表せない場合は誤った輪郭を出さない。シミュレーション開始前は未選択Polygonの一括overlayを描かず、bodyを作らない開始境界契約を維持する。描画確認・LOD切替・保存再読込後の確認は未実施。
- 2026-12-10: 選択中の2DレイヤーでCollisionが有効な場合、Composition Viewportにも既存のコライダー輪郭をエディターオーバーレイとして表示する。`displayColor`と形状設定を使い、レンダー出力には含めない。Polygonの表示にもcollision offsetを反映し、ソルバー形状とのずれを修正した。新しいイベント配線は追加していない。ビルド・Viewportでの描画確認は未実施。
- 2026-12-10: 剛体Windを同じレイヤーが所有する全Dynamic bodyへ1フレーム一度ずつ適用するよう修正した。従来は風を適用した最初のbodyを見つけるとtransformを返していたため、同一レイヤーの追加body・cloneへ風が届かなかった。剛体transformは従来どおり先頭bodyから取得し、Wind適用中もbody配列を追加取得しない。Live Fieldのweightは有限値を0〜1に制限する。Artifactは既存の`x64-Debug-Agent` build treeでビルド成功。風を使う複数body fixtureでの実行確認は未実施。
- 2026-12-10: Composition Settingsにコンポジション単位の2D重力X/Y（px/s²）を追加し、既定値`(0, 980)`、Composition JSONへの保存、Bake sidecarとの設定一致検証を実装した。重力変更時は開始フレームから再生ヘッドまで剛体履歴を再計算する。Artifactを既存のNinja/MSVC Debug build treeでビルドし、hidden VPでfixtureを開いて設定欄`(0, 490)`とPhysics Worldの重力`(0, 490)`を確認した。重力490のHinged Doorをframe 0〜120で逐次評価・キャプチャし、frame 30のドア角0.633 rad、frame 60で1.938 rad、frame 120で2.907 rad、落下箱Y=468.55を記録した。121 PNGから60 fps・121 frame・2.0167秒のH.264 Constrained Baseline/`yuv420p` MP4とアニメーションGIFを生成した。証跡はGit対象外の`captures/physics2d-vp-20261210/gravity-clean-vp-frames/`と同階層の`physics2d-gravity-490-hinged-vp.mp4`、`physics2d-gravity-490-hinged-preview.gif`にある。あわせて、GUI起動引数から`.artifact`/`.artifact.json`を収集する既存処理が未使用でプロジェクト未読込になる問題を修正し、`--lang`の後に指定したfixtureもhidden起動で開くようにした。保存後の再読込とBake sidecarの設定一致・不一致は未確認。
- 2026-12-09: Windows `x64-Debug-Agent` の Artifact をビルドし、UIを表示しないVP実行で剛体落下・床衝突・ヒンジ回転を確認した。Drop and Stack は静的3・動的6 body、重力Y=980で、frame 0〜120の逐次評価後に全6 bodyが床上に残り、代表bodyはframe 40〜120でY≈463に安定した。Hinged Door はframe 0〜120でドア角度が最大約3.04 radまで変化し、落下箱も床上で停止した。動画と状態記録はローカルの `captures/physics2d-vp-20261210/` に保存（Git対象外）。この実行で元のDrop and Stack fixtureの床がX=480から始まり左側bodyを受け止めない配置も判明したため、fixtureの床をX=60へ修正した。逆向きseek、プロパティ変更、保存再読込、Bake/Undoを含む受入は未確認。
- 前向きシークは中間フレームを省略せず、合成・書き出し共通の `goToFrame()` / `setFramePosition()` 経路で順に評価する。後ろ向きシークではキャッシュ姿勢を表示に使い、最初の前進時にコンポジション範囲開始から直前フレームまで剛体ワールドを再構築する。接触solver内部状態はsnapshotで復元できないため、途中状態からそのまま継続しない。sidecarは剛体姿勢、ジョイント署名・アンカー・破断状態、接触イベントfingerprintと件数を保持する。
- この変更のビルド、実行時シーク比較、長距離シークの所要時間は未確認。シミュレーション開始点の編集UIは追加済みだが、保存再読込と開始点をまたぐplayback/seekの受入は未完了。Bake後のキー編集・Undo受入も未完了。
- Composition側の剛体sidecarは `maxCachedFrames` 容量の `ArtifactArray` min-heapへ変更し、フレームごとの木node確保と満杯時の全件最小値走査をなくした。frame順が疎なsidecarも最小frame追い出しを維持する。Joint署名・破断・anchorを各entry内の `ArtifactArray` へ移し、layer数に応じた容量をキャッシュ準備時に確保してentry更新で再利用する。Core `Physics2D::snapshot()` の履歴body配列確保と、rigid-only checkpoint適格性判定のlayer走査は残る。適格性判定はCrowdと他ソルバー条件の走査を2回から1回に統合した。割当て数・frame time・長尺キャッシュ量は未計測であり、制作向け性能の受入前に残る確保の再利用可否を検討し、最大layer/body数で計測する。
- `component.collision.bodyType` をComponentsに整数・段階キーとして公開し、キー／expressionの保存と復元、固定ステップでのモード切替を追加した。Static/KinematicからDynamicへ移る際は直前の編集姿勢差分を初速・角速度へ引き継ぎ、Kinematicは次フレームへの編集姿勢差分を速度としてBox2Dへ渡す。負の開始フレームでも前フレームが存在すれば速度を引き継ぐ。body一覧のコピーはmode評価passで一度にまとめた。ビルド、実行時の連続再生・直接seek・保存再読込での挙動は未検証。
- ComponentsのRigid Body 2D groupはMass、Rotational Inertia、Surface Friction、Fixed Rotation、Restitution、Air Drag、Angular Drag、Gravity Scaleを提供する。Collider groupには0=Auto、1=Rectangle、2=Circle、3=Polygonの形状指定があり、Collision Filtering groupには他レイヤー衝突、自己衝突、category、maskがある。これらは既存の物理routeまたはCollision descriptorへ接続し、レイヤーJSONへ保存する。コード上の表示項目は揃ったが、UI描画、値変更後のシミュレーション、Undo、保存再読込、複数category間の衝突は未確認。
- Composition Settingsにコンポジション範囲・ワークエリアとは独立した2D Physics Simulation Start Frameを追加し、Composition JSONへ保存する。開始前は2D剛体bodyを作成・積分せず編集姿勢を返す。開始前へ戻った際に空のworld objectが残る場合は再利用し、前向き再生は開始境界で剛体を初期化・キャッシュしてから積分する。設定した開始点が現在の再生ヘッドより前なら、再生ヘッドを開始点へ戻して履歴を再計算する。未キャッシュの後ろ向きseekはコンポジション範囲開始から他の剛体ソルバーも含めて再評価し、指定開始フレームより前の2D物理を停止する。永続Bake sidecarにも開始フレームを記録し、一致しない場合は剛体履歴だけでなく、接触・破壊・粒子状態を含むsidecar全体を拒否して再評価する。保存再読込、開始点前後のseek/playback、他ソルバーとの共存は未検証。
- Animationメニューに2D剛体Bakeを追加し、連続したキャッシュ範囲からPosition X/Yと2D Rotationのキーを作る。レイヤー選択がある場合は選択中の非Static bodyに限定し、未選択ならコンポジション内の非Static bodyを一括Bakeする。部分選択では他の相互作用bodyがライブのまま残り動きが変わる可能性をプレビューへ表示する。範囲内の既存キー数と解除される接続ジョイント数を確認するプレビューを挟み、区間外キーを維持し、キー置換とBake対象へ接続するjoint ownerを含む衝突／ジョイントの無効化を1つのMacro Undoへまとめた。確認ダイアログ中にComposition authoring revisionが変わった場合は適用を拒否する。クローン剛体、空間ベジェPositionトラック、物理・オーバーレイ・Variant制御のある親、非可逆な親変換、非一様またはBake範囲中に変化する親scale、せん断・perspective、modifier、layout、式、envelope、override、animation layer、Bake対象または親に作用するComposition Transform Fieldは現在拒否する。親変換を逆変換してレイヤー空間へ戻す計算は実装したが、既存transform channelへ適用した後の姿勢一致、Undo／Redo、保存再読込は未検証。ビルド・テストは未実施。

## 添付画像の要件対応

| 画像 | 実現する操作 | 現行コード | 残る受け入れ |
|---|---|---|---|
| 1 | 剛体設定、重力・風、ばね／ヒンジ、キーフレームImpulseでドア・箱・鎖を動かす | Rigidbody/Joint/Field、Impulse key、collider editを実装。布のgrid解像度、stretch/shear/bend剛性、上辺pin、面積保持はComponents面から設定可能。個別pin/weight作成とBakeは[Professional Soft Body](MILESTONE_PROFESSIONAL_SOFT_BODY_2026-07-11.md)に残る。髪専用のstrand authoringはなく、剛体リンクとjointで組む範囲 | Joint/Impulseの編集とseek・保存再読込を受け入れる。布は上辺固定と風での変形を確認し、個別pin/weight等はSoft Body側の受け入れで確認する |
| 2 | 落下・積み上げ・反発、静的な床、コライダー表示、タイムライン確認とBake | Body Type、Collision、Viewport Bounding Boxのcollider輪郭、rigid frame cache、Position/Rotation Bakeを実装 | start frame境界、連続再生／逆向きseek、Bake前後・Undo/Redo・保存再読込を確認する |
| 3 | 固定レイヤーへ鎖をつなぎ、Pin/Distance/Spring/Weldを選んで風を加える | 固定target proxy、個別local anchor、Joint type selector、Windを実装 | 複数リンクの連鎖、アンカー表示、joint種別変更、風、seek順序を確認する |
| 4 | 反発・摩擦・減衰・重力・dragを調整し、軌跡とキーImpulseを確認する | Restitution/Friction/Air Drag/Angular Drag/Gravity Scale、physics rigid cacheから最大96 frameのposition trail、circle/rectangle/polygonのcollider-shaped ghost、Impulse keyを実装。Static bodyでは物理trailを出さない | bounce、drag、trail gap、ghost形状・姿勢、Static floorに重複ghostが出ないこと、現在位置marker、キーの一回適用を連続再生と直接seekで比較する |
| 5 | 箱の衝突破砕、collider輪郭、Auto/Rectangle/Circle/Polygonの切替 | Contact-driven fracture、Collider Shape selector、選択輪郭とBounding Box表示を実装 | fractureの表示・再生順序・Undo、shape切替後の輪郭と実body一致を確認する |

この表の実装状況はコード上の存在を示す。各項目の実機受け入れはまだ完了していない。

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
- `physics.impulse.x/y`はキーが置かれたcomposition frameの固定ステップで一度だけDynamic bodyへ適用する。キー間の補間値を力として連続適用せず、cloneも所有layerのイベントを共有する。逐次再生、直接seek、キャッシュ無効後の再評価でイベント回数と結果が一致することを確認する。
- 重力とpx/物理単位の尺度はコンポジションで管理する。レイヤー別の摩擦、反発、減衰、重力倍率はComponentsで編集し、Viewportではコライダー輪郭とジョイントアンカーを確認・調整できる。Box/Circle寸法とoffsetの直接編集コードは[専用計画](MILESTONE_2D_COLLIDER_VIEWPORT_EDIT_2026-09-19.md)に追加済みだが、実機・Undo受入は未確認。親の非一様スケールでせん断が生じる場合は、形状変換を検証するまで対応範囲を明示する。

## 3. 確定して再編集する

- 相互作用する剛体群をまとめて選び、指定区間の評価結果をPosition・RotationへBakeする。区間外のキーを維持し、区間内のライブ物理を解除する。既存キーの置換を確定前に表示し、一回のUndoでキーと物理設定を復元する。
- Bakeは編集できるコンポジションフレーム単位の結果。ステップ間の衝突を含むレンダー結果を確定する用途には、別途サブフレーム評価を保持する。
- Bakeの入力は、現在のauthoring revisionと一致する連続した2D rigid frame snapshot。snapshotは各bodyのcomposition-space位置・角度を持つ。layer collision local bounds centerをbody poseへ写し、現在のglobal transformが同じcenterを写す点を基準に目標global transformを構成する。
- 2D階層は `local * parentGlobal` の順で合成する。目標local transformは `desiredGlobal * inverse(parentGlobal)` から求める。親変換が非可逆、非一様scale・せん断・perspectiveを持つ、またはBake範囲中にscaleが変化する場合は、Position/Rotation channelだけでは形状を保てないためBakeを拒否する。modifier・layout・式など結果を既存channelで再現できない場合も同様とする。親なしlayerはidentityを使う。
- Bakeは選択対象すべての既存Position/Rotation keyframe配列と物理設定を先に保存し、区間内の整数コンポジションframeにlinear keyを作る。区間外keyは保持し、区間内に既存keyがあれば置換内容をpreviewへ提示する。適用と物理解除は一つのUndo transactionにまとめ、失敗・cancelでは変更前の配列と設定を保つ。
- 相互作用したdynamic bodyを一部だけBakeすると、残したlive bodyとの接触関係が変わる。現実装はレイヤー選択があれば選択中のbodyだけを対象にし、未選択なら全bodyを対象にする。部分選択時は、残ったlive bodyとの相互作用が変わる可能性を適用前に明示する。

## 受入順序

- [2D Collider Viewport Edit](MILESTONE_2D_COLLIDER_VIEWPORT_EDIT_2026-09-19.md)のPhase 1/2を受け入れる。Box/Circle寸法とoffsetの局所編集、Auto/Polygonの読み取り専用表示、非対応レイヤーでの開始拒否、ドラッグ中のシミュレーション非更新、確定時の単一同期とUndo/Redo、Esc取消、D3D12/Vulkan双方の表示を確認する。
- Collision Filteringでは、category AのmaskにBがあり、category BのmaskにもAがある場合だけ別レイヤー同士が衝突することを確認する。片側のbitを外した場合と「Collide With Other Layers」を切った場合は別レイヤー接触が止まり、「Self Collision」は同じlayer entryのclone同士だけに作用する。同じcategory値を持つ別layer entryをselfとして誤除外しないことも確認する。
- Collider ShapeのAuto/Rectangle/Circle/Polygonを切り替え、Componentsの値、viewport輪郭、実body形状が揃うことを確認する。既存bodyへの形状・filter変更、Undo/Redo、layer保存再読込で設定と挙動が戻ることを確認する。Components UIは`ja` / `en` / `zh` / `zh-TW`で表示欠けや値編集の破綻がないことを確認する。
- PhysicsとComponentsで共有するRestitution、Air Drag、Angular Drag、Gravity Scaleのラベル・範囲・優先順位が、表示面の再構築順とUndo後のcache同期で変化しないことを確認する。
- Joint type、target layer、anchor、spring、angle/linear limit、motor、break force/torqueをそれぞれ編集・Undo/Redoし、Components表示と実ジョイント状態が一致することを確認する。
- PhysicsのGravity、damping、restitution、wind、wiggle設定を編集し、値の再表示、Undo/Redo、シミュレーションへの反映を確認する。
- Impulse X/Yへ同時・片軸・連続frameのキーを置き、Dynamic/Static/Kinematic、clone、開始frame境界を含む逐次再生と直接seekで適用対象・イベント回数・結果を確認する。Undo/Redoとlayer save/load後のキー維持も確認する。
1. 開始フレームより前に、Viewport描画・任意フレームのtransform評価・Collision/Joint設定変更を行ってもComposition剛体bodyが生成・積分されず、編集姿勢が維持されることを確認する。床・三つ以上の剛体・駆動ジョイントを含むシーンでは、連続再生、逆向きスクラブ、キャッシュ消去後の直接シーク、書き出し相当の順序を比較する。同一ビルドと入力で姿勢、接触イベント、破断状態が一致することを確認する。異なるCPUやビルド間のビット一致は別契約とする。
2. 23.976/29.97/60 fpsと途中開始の書き出しで時刻のずれがないこと、負のコンポジション開始フレームを含む範囲でDynamicへの切替速度が正しいこと、駆動カーブを編集した後に旧結果を表示しないこと、物理への切り替えで位置や角度が飛ばないことを確認する。
3. Bake前後のフレーム姿勢、区間外のキー、Undo、保存と再読込を確認する。[既存のヘッドレス2D物理確認](../../tests/physics2d_visual/README.md)はCoreの剛体崩壊・ジョイント動作を画像から検査する。Composition向け[`CompositionPhysics2DContractTest`](../../tests/Artifact/CompositionPhysics2DContractTest.cpp)には、開始前のCollision/Joint設定とtransform参照でbodyを作らず開始フレームで生成する状態契約、負の構図フレームでStaticからDynamicへ移る際の線速度・最短角度差による角速度handoff契約、床と2体のDynamic bodyによる直接forward seek・逐次評価・キャッシュrewind/replayの全body snapshot列およびlive world比較、順序付き接触イベントfingerprint・件数の一致、連続rigid snapshot範囲だけをBake適格とし開始前と欠落frameを拒否して範囲内キャッシュを復元できる契約、負のフレーム範囲におけるSimulation Start FrameのComposition JSON往復契約、sidecarの有効import後に開始点を変えると旧sidecarを拒否する契約を追加した。未開始frameを含むsidecarは拒否され、拒否時に既存キャッシュを維持する契約も加えた。Undo公開コマンドの契約では、合成keyframeとCollision/Joint解除を一つのmacroで適用し、区間外key維持・Undo・Redoを確認する。全項目は未ビルド・未実行で合否未確認。ジョイント破断latchを含む複数bodyの契約、cache invalidation後の比較、実rigid snapshotからのBake数値一致、不正anchor sidecarの拒否契約は未確認であり、追加後に[PNG連番からのレビュー動画](../../tools/TEST_VIDEO_CAPTURE.md)も目視確認に使う。
