#!/usr/bin/env python3
"""Composition Viewport のパス／チャンネル分割表示を自動判定する。

`ArtifactCompositionViewportChannelTest`（tests/Artifact/
CompositionViewportChannelTestMain.cpp）の MCP stdio を駆動し、全31表示
モードについて「実際に VP へパス別の表示が出るか」を機械判定する。
従来は MCP で切替えて capture を目視する手動確認だった
（docs/done/MILESTONE_COMPOSITION_VIEWPORT_CHANNEL_TEST_2026-10-18.md）。

判定は `viewport.inspectPixels` の3信号で行う:
  presented       : beauty 読戻し（表示モードに依存せず不変であるべき）
  channelDisplay  : GPU 表示サーフェス読戻し（GPU 経路のモードで有効）
  sourceAov       : ソース AOV 読戻し（CPU フォールバック経路の入力）

経路の前提（製品コードの実測に基づく）:
  - GPU 経路: finalizeGpuRenderToViewport が channelDisplay サーフェスを生成
    （R/G/B/Alpha、Albedo/Normal/Velocity/Position/UV の単成分＋合成、
    Unpremultiplied/Luminance/Matte）。Emission は emissionSRV の割当て。
  - CPU 経路: channelDisplay は無効で、readbackViewportChannelImage が
    読戻し画像を合成空間へオーバーレイする（Depth / Object ID /
    Material ID / RGBA）。この経路の表示は入力 AOV の一様性で判定する
    （Depth の疑似カラーは単調写像のため入力が一様でなければ表示も一様
    にはならない。Object/Material ID は通常読戻しが [0,1] クランプで
    payload を失うため一様性は情報扱い）。
  - 固定 fixture の構造上、一様が正しいモードがある（静止フレームの
    Velocity、UV の無い OBJ の UV、単一マテリアルの Albedo、発光の無い
    Emission）。これらは available のみ必須とし、一様性は情報として記録。

使い方:
    python tools/test_viewport_channel_display.py \
        --server out/build/x64-Debug/bin/Debug/ArtifactCompositionViewportChannelTest.exe

    # 判定対象を絞る / キャプチャ画像も保存する
    ... --modes R,G,Depth --capture --output-dir captures/vp-channel

    # ベースライン記録と差分照合
    ... --record baseline.json
    ... --baseline baseline.json

このスクリプトはビルドを行わない。exe のビルドと起動は利用者側の指示で
行うこと（AGENTS.md のビルド／テスト実行ゲート）。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_mcp_client import StdioClient, save_images  # noqa: E402


@dataclass(frozen=True)
class ModeExpectation:
    label: str  # harness のコンボ表示名（setChannel の引数）
    route: str  # "gpu" | "cpu" | "color"
    # 表示の存在を判定する信号。"channelDisplay" / "sourceAov:<name>" /
    # "either:channelDisplay,sourceAov:<name>" / None（presented のみ）
    display_signal: str | None
    vary_required: bool  # 信号が一様でないことを要求するか（fixture 構造準拠）
    group: str  # beauty 不変性チェックのグループ（"chart" | "aov"）
    known_issue: str | None = None  # 2026-10-18 マイルストーンで確認済みの既知問題
    note: str = ""


# kChannelOptions（CompositionViewportChannelTestMain.cpp）と同順・同ラベル。
MODE_EXPECTATIONS: tuple[ModeExpectation, ...] = (
    ModeExpectation("RGB", "color", "presented", True, "chart"),
    ModeExpectation("Alpha", "gpu", "channelDisplay", True, "chart",
                    known_issue="2026-10-18: VP全体が白くアルファランプが見えない"),
    ModeExpectation("RGBA", "cpu", None, False, "chart",
                    note="CPU合成（横並べ）のため presented 不変性のみ判定。具体表示はcapture目視が要る"),
    ModeExpectation("R", "gpu", "channelDisplay", True, "chart"),
    ModeExpectation("G", "gpu", "channelDisplay", True, "chart"),
    ModeExpectation("B", "gpu", "channelDisplay", True, "chart"),
    ModeExpectation("Depth", "cpu", "sourceAov:depth", True, "aov",
                    known_issue="2026-10-18: OBJ単体でも一様なマゼンタ"),
    ModeExpectation("Emission", "gpu", "either:channelDisplay,sourceAov:emission", False, "aov",
                    note="fixture OBJ に発光マテリアルが無いため一様（黒）が正常"),
    ModeExpectation("Object ID", "cpu", "sourceAov:objectId", False, "aov",
                    note="通常読戻しは[0,1]クランプでID payloadを失うため一様性は情報扱い"),
    ModeExpectation("Material ID", "cpu", "sourceAov:materialId", False, "aov",
                    note="Object ID と同じクランプの注記"),
    ModeExpectation("Albedo", "gpu", "channelDisplay", False, "aov",
                    note="単一マテリアル fixture のため一様であり得る"),
    ModeExpectation("Albedo R", "gpu", "channelDisplay", False, "aov"),
    ModeExpectation("Albedo G", "gpu", "channelDisplay", False, "aov"),
    ModeExpectation("Albedo B", "gpu", "channelDisplay", False, "aov"),
    ModeExpectation("Normal", "gpu", "channelDisplay", True, "aov",
                    known_issue="2026-10-18: OBJ単体でも一様な淡色"),
    ModeExpectation("Normal X", "gpu", "channelDisplay", True, "aov"),
    ModeExpectation("Normal Y", "gpu", "channelDisplay", True, "aov"),
    ModeExpectation("Normal Z", "gpu", "channelDisplay", True, "aov"),
    ModeExpectation("Velocity", "gpu", "channelDisplay", False, "aov",
                    note="静止フレームのためベロシティ0（一様）が正常。再生中確認は別途"),
    ModeExpectation("Velocity X", "gpu", "channelDisplay", False, "aov"),
    ModeExpectation("Velocity Y", "gpu", "channelDisplay", False, "aov"),
    ModeExpectation("Position", "gpu", "channelDisplay", True, "aov"),
    ModeExpectation("Position X", "gpu", "channelDisplay", True, "aov"),
    ModeExpectation("Position Y", "gpu", "channelDisplay", True, "aov"),
    ModeExpectation("Position Z", "gpu", "channelDisplay", True, "aov"),
    ModeExpectation("UV", "gpu", "channelDisplay", False, "aov",
                    known_issue="2026-10-18: OBJ単体でも黒（ただしfixture OBJにvtが無い）",
                    note="fixture OBJ に UV が無いため一様（黒）が正常な可能性"),
    ModeExpectation("U", "gpu", "channelDisplay", False, "aov"),
    ModeExpectation("V", "gpu", "channelDisplay", False, "aov"),
    ModeExpectation("Unpremultiplied", "gpu", "channelDisplay", True, "chart"),
    ModeExpectation("Luminance", "gpu", "channelDisplay", True, "chart"),
    ModeExpectation("Matte", "gpu", "channelDisplay", True, "chart"),
)


def _signal(payload: dict, spec: ModeExpectation) -> dict | None:
    kind = spec.display_signal
    if kind is None:
        return None
    if kind.startswith("either:"):
        for part in kind.split(":", 1)[1].split(","):
            found = _resolve(payload, part)
            if found is not None and found.get("available"):
                return found
        return None
    return _resolve(payload, kind)


def _resolve(payload: dict, ref: str) -> dict | None:
    if ref.startswith("sourceAov:"):
        return (payload.get("sourceAov") or {}).get(ref.split(":", 1)[1])
    return payload.get(ref)


def is_available(summary: dict | None) -> bool:
    return bool(summary and summary.get("available"))


def is_non_uniform(summary: dict | None) -> bool:
    """min<max がいずれかのチャンネルにある（一様画像でない）こと。"""
    if not is_available(summary):
        return False
    lows = summary.get("minRGBA") or []
    highs = summary.get("maxRGBA") or []
    return any(int(lo) < int(hi) for lo, hi in zip(lows, highs))


def signal_signature(summary: dict | None) -> dict:
    """ベースライン照合用の要約（available と一様性と presented サンプル）。"""
    if not is_available(summary):
        return {"available": False}
    return {
        "available": True,
        "nonUniform": is_non_uniform(summary),
        "width": summary.get("width"),
        "height": summary.get("height"),
        "minRGBA": summary.get("minRGBA"),
        "maxRGBA": summary.get("maxRGBA"),
        "samplesXYRGBA": summary.get("samplesXYRGBA"),
    }


def evaluate_mode(
    spec: ModeExpectation,
    payload: dict,
    group_baseline_presented: dict | None,
) -> dict:
    """1モード分の inspectPixels ペイロードを判定する（純関数）。"""
    checks: list[dict] = []

    def check(name: str, ok: bool, detail: str, required: bool = True) -> None:
        checks.append({"check": name, "ok": ok, "required": required, "detail": detail})

    # beauty 不変性: 表示モードを変えても presented（beauty 読戻し）は
    # 同一グループ内で同一であるべき（表示専用変換が beauty を汚さないこと）。
    presented = payload.get("presented") or {}
    check("presented_available", is_available(presented),
          "beauty presented readback available")
    if group_baseline_presented is not None:
        same = signal_signature(presented) == signal_signature(group_baseline_presented)
        check("beauty_invariant_in_group", same,
              "presented identical to group baseline" if same
              else "presented differs from group baseline (display mode mutated beauty?)")

    # 経路別 available 契約
    channel_display = payload.get("channelDisplay") or {}
    if spec.route == "color":
        check("channel_display_unavailable", not is_available(channel_display),
              "Color mode must not produce a channel display surface")
    elif spec.route == "cpu":
        check("channel_display_unavailable", not is_available(channel_display),
              "CPU fallback route: GPU channel display surface must be absent")

    # 表示信号の存在と一様性
    signal = _signal(payload, spec)
    if spec.display_signal is not None:
        check("display_signal_available", is_available(signal),
              f"signal {spec.display_signal} available" if is_available(signal)
              else f"signal {spec.display_signal} NOT available")
        if is_available(signal):
            non_uniform = is_non_uniform(signal)
            if spec.vary_required:
                check("display_non_uniform", non_uniform,
                      "signal varies across fixture" if non_uniform
                      else "signal is UNIFORM where fixture varies (pass display broken?)")
            else:
                checks.append({"check": "display_non_uniform", "ok": non_uniform,
                               "required": False,
                               "detail": "informational: uniform may be correct for this fixture"})
    elif spec.route == "cpu":
        checks.append({"check": "display_signal", "ok": True, "required": False,
                       "detail": spec.note or "CPU route (no spectrum signal)"})

    failed = [c for c in checks if c["required"] and not c["ok"]]
    verdict = "FAIL" if failed else "PASS"
    return {
        "mode": spec.label,
        "route": spec.route,
        "verdict": verdict,
        "knownIssue": spec.known_issue,
        "note": spec.note,
        "checks": checks,
    }


def compare_baseline(label: str, payload: dict, recorded: dict) -> list[str]:
    """記録済みベースラインとの available/一様性/presented の差分を返す。"""
    diffs: list[str] = []
    for key in ("presented", "channelDisplay"):
        now = signal_signature(payload.get(key) or {})
        before = recorded.get(key) or {"available": False}
        if now != before:
            diffs.append(f"{label}: {key} changed (before={before} now={now})")
    recorded_sources = recorded.get("sourceAov") or {}
    now_sources = payload.get("sourceAov") or {}
    for name in sorted(set(recorded_sources) | set(now_sources)):
        now = signal_signature(now_sources.get(name))
        before = recorded_sources.get(name) or {"available": False}
        if now != before:
            diffs.append(f"{label}: sourceAov.{name} changed (before={before} now={now})")
    return diffs


def structured(result: dict) -> dict:
    content = result.get("structuredContent")
    if isinstance(content, dict):
        return content
    for block in result.get("content", []):
        if block.get("type") == "text" and block.get("text"):
            try:
                parsed = json.loads(block["text"])
            except json.JSONDecodeError:
                continue
            if isinstance(parsed, dict):
                return parsed
    return result


def call_tool(client: StdioClient, name: str, arguments: dict) -> dict:
    result = client.request("tools/call", {"name": name, "arguments": arguments})
    if result.get("isError"):
        raise RuntimeError(f"{name} failed: {result.get('structuredContent', result)}")
    return structured(result)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", required=True, type=Path,
                        help="ArtifactCompositionViewportChannelTest.exe")
    parser.add_argument("--output-dir", type=Path,
                        default=Path("captures") / "viewport-channel-display")
    parser.add_argument("--modes", help="comma-separated mode labels (subset)")
    parser.add_argument("--capture", action="store_true",
                        help="also save a window capture PNG per mode (evidence)")
    parser.add_argument("--record", type=Path, help="write per-mode signatures as baseline JSON")
    parser.add_argument("--baseline", type=Path, help="compare against a recorded baseline JSON")
    parser.add_argument("--timeout", type=float, default=180)
    args = parser.parse_args(argv)

    selected = [s for s in MODE_EXPECTATIONS]
    if args.modes:
        wanted = {m.strip().lower() for m in args.modes.split(",") if m.strip()}
        selected = [s for s in MODE_EXPECTATIONS if s.label.lower() in wanted]
        if not selected:
            print(f"error: no modes matched --modes {args.modes}", file=sys.stderr)
            return 2

    baseline = {}
    if args.baseline:
        baseline = json.loads(args.baseline.read_text(encoding="utf-8-sig")).get("modes", {})

    server = args.server.resolve(strict=True)
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    environment = os.environ.copy()
    environment["PATH"] = str(server.parent) + os.pathsep + environment.get("PATH", "")

    report: dict = {"server": str(server), "modes": {}, "results": []}
    failures = 0
    recorded: dict = {}
    log_path = output / "server-stderr.log"
    client: StdioClient | None = None
    try:
        with log_path.open("wb") as log:
            client = StdioClient([str(server), "--mcp-stdio"], environment, log, args.timeout)
            report["serverPid"] = client.process.pid
            client.request("server/discover", {})
            group_baselines: dict[str, dict | None] = {}
            for index, spec in enumerate(selected):
                state = call_tool(client, "viewport.setChannel", {"name": spec.label})
                if state.get("error"):
                    raise RuntimeError(f"setChannel({spec.label}): {state['error']}")
                payload = call_tool(client, "viewport.inspectPixels", {})
                if payload.get("error"):
                    raise RuntimeError(f"inspectPixels({spec.label}): {payload['error']}")
                baseline_presented = group_baselines.get(spec.group)
                verdict = evaluate_mode(spec, payload, baseline_presented)
                if baseline_presented is None and is_available(payload.get("presented")):
                    group_baselines[spec.group] = payload.get("presented") or {}
                if spec.label in baseline:
                    diffs = compare_baseline(spec.label, payload, baseline[spec.label])
                    for diff in diffs:
                        verdict["checks"].append(
                            {"check": "baseline_match", "ok": False, "required": True,
                             "detail": diff})
                    if diffs:
                        verdict["verdict"] = "FAIL"
                images: list[str] = []
                if args.capture:
                    captured = client.request(
                        "tools/call",
                        {"name": "viewport.capture", "arguments": {}})
                    if not captured.get("isError"):
                        payload_capture = structured(captured)
                        images = save_images(
                            {"content": payload_capture.get("mcpContent", [])},
                            output, f"{index:02d}_{spec.label.replace(' ', '_')}.png", index)
                verdict["images"] = images
                report["results"].append(verdict)
                recorded[spec.label] = {
                    "presented": signal_signature(payload.get("presented")),
                    "channelDisplay": signal_signature(payload.get("channelDisplay")),
                    "sourceAov": {
                        name: signal_signature(summary)
                        for name, summary in sorted((payload.get("sourceAov") or {}).items())
                    },
                }
                mark = "PASS" if verdict["verdict"] == "PASS" else "FAIL"
                if verdict["verdict"] != "PASS":
                    failures += 1
                known = f" [known issue: {spec.known_issue}]" if spec.known_issue and verdict["verdict"] != "PASS" else ""
                print(f"{index + 1}/{len(selected)} {spec.label}: {mark}{known}", flush=True)
    except Exception as error:
        report["error"] = str(error)
        failures += 1
        print(f"error: {error}", file=sys.stderr)
    finally:
        if client is not None:
            report["shutdown"] = client.close(5)
            if report["shutdown"] != "exited-after-stdin-close":
                failures += 1

    report["modes"] = recorded
    report["passed"] = failures == 0
    report_path = output / "result.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                           encoding="utf-8")
    if args.record:
        args.record.write_text(
            json.dumps({"modes": recorded}, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8")
        print(f"baseline written: {args.record}")
    print(f"{'PASS' if failures == 0 else 'FAIL'}: {report_path} "
          f"({len(selected)} modes, {failures} failing)")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
