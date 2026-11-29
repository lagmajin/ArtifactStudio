# Audio Mixer concept

**最終更新:** 2026-11-23

**採用状況:** 2026-09-08 ユーザー採用済み。主要外観・操作部品を実装。2026-11-23 時点でビルドは成功、実画面・実音声検証は未実施。内蔵 imagegen を使用。

[モック画像](audio-mixer-dcc-concept-2026-09-08.png)

6 source channels + Master、長いフェーダー、ステレオメーター、チャコール＋アンバー配色。画像内の機能は実装済みを意味しない。実装の列数と名前は現在のコンポジションの実レイヤーに従う。

## 2026-09-08 実装

- `ArtifactCompositionAudioMixerWidget.cppm`: ヘッダーを1行に整理し、現在コンポジション名とRouting導線を表示。チャンネル列の右端へMasterを配置。フッターに既存Playback Serviceを呼ぶ再生・一時停止・停止を追加。
- `ArtifactCompositionAudioMixerPresentation.cppm`: チャコールの176px幅ストリップ、下端の細いチャンネル色、2段FX欄、Output→FX→Pan→Mute/Solo→フェーダーの順に配置。FXの描画と当たり判定を共通の矩形に統一。操作フォーカスのあるチャンネルをアンバー枠で表示（レイヤー選択同期とは別）。
- `ArtifactAudioMixerControls.cppm`: 銀色のフェーダーキャップ、アンバーの指標・パンノブ、固定dB閾値の分割メーター。QProxyStyleの形状をフェーダー描画とネイティブ入力で共有。0 dBを正確なステップに取り、無音から既存のgain上限2.0までの対数表示へ変更。
- ノブは相対ドラッグ、Shift微調整、フォーカス内の矢印キーとホイール、Home／ダブルクリックの中央復帰。フェーダーはダブルクリックで0 dB復帰、フォーカス中のみホイール入力。既存の音量・パン・Mute/Solo・Undo経路を利用。
- `Artifact/App/Icon/Studio/mixer_*.svg`: panel / routing / mute / solo / power / play / pause / stop のオリジナルSVGを追加して使用。既存のアイコンGLOBにより収集される。CMake編集・実行は行っていない。
- Masterメーターへフェーダー位置を信号レベルとして表示していた処理を撤去。MasterのPanは操作不能と明示。

## 2026-11-22 実装: チャンネル名のインライン編集

- `ArtifactCompositionAudioMixerPresentation.cpp`: 各 source strip の名前ラベルをダブルクリック、またはフォーカス中の Enter でインライン編集へ入る。Enter で確定、Escape でキャンセル、フォーカスアウトで確定。
- 確定時は既存 `ArtifactProjectService::renameLayerInCurrentComposition()` を呼ぶため、リネームの Undo／プロジェクト保存は既存経路をそのまま利用する。
- 新規 signal/slot 接続は追加していない。エディタはコールバックで確定し、既存 `eventFilter` を拡張して入力を受け取る。固定キーは追加せず、Enter はフォーカス中の標準活性化として扱う。
- 2026-08 の既知課題だった「layer volume/pan の二重適用」は現行ツリーで修正済み（この作業では変更していない）。
- 検証結果（2026-11-22）: 既存ビルドツリー `out/build/x64-Debug-Agent` を再利用し、`Artifact` ターゲットのビルドは成功。初回リンクは `rc.exe` 不在（LNK1158）で失敗したが、Windows SDK の bin を PATH に追加して解消。
- `ArtifactAudioLayer*` 統合テストは 4 件中 1 件通過（`ArtifactAudioLayerSourceRecoveryIntegrationTest`）、3 件失敗（Render / ProjectReload / SeekAlignment）。失敗内容は render/mux、mute mix、seek alignment のサンプル差で、テストソースはミキサーウィジェットを参照しておらず今回の変更とは無関係。
- `ArtifactCoreAudioMixerRoutingTest` は既存テスト側のコンパイルエラー（`AudioMixerRoutingTest.cpp:307` の `SharedPtr` への raw pointer 変換、C2440）のため未実行。
- 実画面・実音声・Undo／保存の実機一致は未確認。

## 2026-11-23 実装: 状態集約とメーター改善

- `ArtifactCompositionAudioMixerPresentation.cpp`: Master の静的出力プレースホルダをラウドネス表示へ置換。`AudioSpectrum::measurement()`（M / S / I / LRA / TP）を Core から直接読み、近似値であることをツールチップで明示。取得元は `AudioMixerMasterBus::coreBus()` の output buffer で、Advanced Mixer と同じ契約。
- メーター更新を 4 引数 `setLevels(left, right, peakLeft, peakRight)` に統一し、ピーク線が現在値で上書きされないようにした。
- `ArtifactAudioMixerControls.cpp`: `AudioLevelMeterWidget` がピークホールドを自前で保持し、`timerEvent` で 3 dB/500 ms ずつ減衰。ダブルクリックで `resetPeaks()`。新規 signal/slot 接続なし。
- ビルドは `Artifact` ターゲットで成功（2026-11-23）。実画面・実音声でのメーター追従、ラウドネス値の外部メーター一致は未検証。

## 2026-11-23 実装: route graph 診断

- `AudioMixerWidget` の既存 PDC / Tail ラベルを read-only の route graph 表示へ拡張。バス数、各バスの primary route（`bus -> target`）、sidechain send（送り先・量・pre/post）、PDC / Tail を 1 枚で読める。
- Core の `getAllBuses()` / `getRoutingTarget()` / `getSideChainSends()` / `isSideChainSendPreFader()` / `graphLatencySamples()` / `graphTailSamples()` のみを使用。新規 signal/slot 接続なし。
- 既存 `updateAllMeters()` のタイマーから 500 ms 間隔で更新し、30 fps のたびにバスを走査しない。表示行は 12 行までに制限。
- 初回ビルドは別セッションのビルドと競合して post-build の翻訳コピーが失敗したが、競合終了後の再ビルドで成功。実画面での経路表示・更新頻度は未検証。

## 2026-11-23 実装: gain staging 表示

- 同じ診断ラベルへゲイン所有箇所を追加。各バス行に `bus neutral`（Layer bus は PCM 側でゲイン適用済みのためフェーダーが無効）または `bus X dB`（Group / Return / VCA）を表示。
- 末尾に `Gain: layer PCM -> bus neutral -> master X dB -> out Y dB [MUTED]` を表示。X は Core master bus、Y は `ArtifactAudioService::masterVolume()` を dB 変換した playback 出力ゲイン。
- layer 側の fader / clip gain / fade が先に掛かり、bus が中立であることを明示することで、二重適用や無音の原因を追えるようにした。新規 signal/slot 接続なし。
- ビルドは `Artifact` ターゲットで成功。実画面での数値と実際の出力の一致は未検証。

## 2026-11-23 精査結果の修正（1〜5）

1. **ピークリセット**: `AudioLevelMeterWidget` に `peaksResetRequested` コールバックを追加し、ダブルクリック時に strip 側の保持ピークもクリア。未接続だった `AudioMixer::resetAllPeaks()` をフッターの `Reset Peaks` ボタンへ接続（既存 `AudioRoutingButton` の callback を使用、新規 signal/slot なし）。
2. **Layer bus フェーダー**: `AudioMixerWidget` で Layer bus のフェーダーを disabled にし、音量はレイヤー PCM 側で行う旨をツールチップ／AccessibleDescription で明示。
3. **停止時リセット**: strip / master 行の `timerEvent`（500 ms）で `ArtifactPlaybackService::isStopped()` を見て、ピークとラウドネス表示をリセット。`updateLoudness()` は停止中は測定を再開しない。
4. **状態集約**: Composition Mixer のサマリに `gain: master X dB -> out Y dB` を追加。
5. **waveform**: strip に `AudioMixerWaveformWidget`（owner-draw）を追加し、`ArtifactAudioLayer::buildWaveformData(128)` の peaks をレイヤー ID 変更時のみ再生成して表示。
- ビルドは `Artifact` ターゲットで成功。実画面・実音声でのピーク／ラウドネス追従、waveform の見え方、多数レイヤー時のレイアウトは未検証。

## 部品生成と適用範囲

### ノブ参照の更新（2026-09-08）

ユーザー提供の [FabFilter Pro-Q 4参考画像](pro-q-4-knob-reference-2026-09-08.webp) をノブ外観の参照に採用。フェーダー、アイコン、メーター、全体レイアウトは既存案の採用を維持する。

ノブのみ暗いフラットな円盤、細い外周リング、円盤から離したアンバーの値の弧、短い外周指標へ調整。パンは中央を起点に左右へ弧が伸びる仕様とし、中央目印と控えめなフォーカスリングを残す。参照画像のEQグラフ、ブランド表示、配色全体、動的EQの赤い帯やパネル構成は転用しない。値・ドラッグ・キー操作・Undo経路は変更していない。静的差分確認のみ、ビルド・実画面確認は未実施。

[生成した部品見本](audio-mixer-controls-reference-2026-09-08.png) は内蔵imagegenによるスタイル参照。実際の操作部品はSVGと既存owner-draw部品で実装し、生成画像をUIへ貼り付けていない。見本の50Lノブの指標やフェーダー目盛りの不整合は再現しない。

Qt DCC UIレビュー方針に従い、余白・チャンネル間の区切り・編集数値・フォーカス表示を局所的に整理。QtCSS、新規signal/slot接続、QImage、標準コンテナへの置換は追加していない。ArtifactCore / ArtifactWidgets / Viewport は変更していない。

モックのInput選択、Follow Selection、Master insert、DIM、BPM、サンプルレート／DSP表示、タイムコードは今回追加していない。既存Routing画面とFXメニューを維持する。実機では狭いdock／DPI、フェーダーの端点と0 dB、パン・Undo、FXメニュー、実音声メーター、Composition切替、再生操作の確認が必要。

## Parts generation prompt

Use case: ui-mockup. Create a high fidelity component reference sheet for ArtifactStudio's approved charcoal and amber Audio Mixer desktop DCC UI. Landscape 16:9 image, flat front view, no perspective. Charcoal #242629 background, subtly lighter #303236 control surfaces, off-white text, amber #e4ad53 accent. Three clearly labeled sections: 'ICONS', 'FADER', 'PAN'. ICONS: original bold solid 16px-readable mixer sliders icon, routing branching icon, loudspeaker mute icon, headphones solo icon, power icon, presented at enlarged size with a small actual-size companion. FADER: two tall narrow vertical audio faders, idle and focused, dark recessed rail, satin silver rectangular cap with three horizontal grip lines, amber center index; calibrated +6, 0, -6, -12, -24, -36, -48, -60 scale; subtle amber focus outline on focused version. PAN: three rotary knobs at 50L, C, 50R with matte charcoal circular body, softly beveled rim, clear amber radial index and partial amber arc, small amber numeric labels below. Practical restrained professional Qt/DCC controls, crisp geometry, engineering reference rather than advertisement, no shiny chrome or extreme shadows, no neon, no full application screenshot. These are design references for scalable SVG icons and interactive owner-drawn controls.

## Generation prompt

Use case: ui-mockup. Generate one high-fidelity desktop UI screenshot mockup for ArtifactStudio Audio Mixer, landscape 16:9, sharp legible English UI. Professional dense DCC application panel inspired by After Effects audio workflow and modern DAW mixers. Entire image is a flat front-facing application panel, no physical monitor, no perspective. Charcoal gray #242629 background, slightly lighter #303236 channel strips, off-white labels, restrained amber #e4ad53 editable numbers and active accents, green level meters with yellow peaks and red only for clipping. Compact square controls, bold clear icons, subtle separators, no oversized rounded cards, no glowing futuristic effects. Header 'Audio Mixer' and composition selector 'Composition 01', compact 'Follow Selection' control. Main content six consistent vertical source strips named 'Dialogue', 'Music', 'Ambience', 'Foley', 'Impact', 'Voice FX', then a clearly separated 'Master' strip. Each strip has short input/output routing labels, two compact insert slots, pan knob with value, M and S buttons, long calibrated dB fader with adjacent stereo meter and peak readout, channel name with subtle color underline. Music is selected using a thin amber outline. Master has larger stereo meters, clearly labeled L R, Output Stereo. Bottom compact transport with play pause stop, timecode '00:00:12:08', '48 kHz', no timeline taking space. Functional believable engineering-ready UI, generous fader travel, aligned controls, minimal repetitive text, all seven strips fully visible. Deliver only the mockup image.
