#!/usr/bin/env python3
"""Rank possible overlaps among the NFP, DAW, and VPO milestone proposals.

This is a review aid, not a duplicate verdict. It reads the planned milestone
documents and prints candidate pairs; it does not edit or move any document.

Usage:
    python tools/audit_backlog_duplicates.py
    python tools/audit_backlog_duplicates.py --format json
    python tools/audit_backlog_duplicates.py --min-score 0.16 --output temp/backlog-overlaps.json
"""

from __future__ import annotations

import argparse
import json
import math
import re
from dataclasses import asdict, dataclass
from itertools import combinations
from pathlib import Path


SERIES_RE = re.compile(r"^MILESTONE_(NFP|DAW|VPO)(\d{1,2})_", re.IGNORECASE)
TITLE_RE = re.compile(r"^#\s+(.+?)\s*$", re.MULTILINE)
PRIORITY_RE = re.compile(r"^\*\*優先度:\*\*\s*効果\s*(.+?)\s*/\s*コスト\s*(.+?)\s*$", re.MULTILINE)
PURPOSE_RE = re.compile(
    r"^##\s*1[.．]?\s*目的\s*$([\s\S]*?)(?=^##\s|\Z)", re.MULTILINE
)
LATIN_TOKEN_RE = re.compile(r"[a-z][a-z0-9_+-]{1,}")
CJK_RUN_RE = re.compile(r"[\u3040-\u30ff\u3400-\u9fff]+")

# Common Japanese function-word pairs and generic milestone wording. These
# suppress boilerplate overlap while leaving feature terms for human review.
STOP_BIGRAMS = {
    "への", "に対", "にお", "おけ", "ける", "する", "して", "ため", "よび",
    "など", "こと", "から", "まで", "また", "とし", "とな", "につ", "いて",
    "もの", "場合", "既存", "新規", "実装", "対応", "追加", "現在", "現状",
    "機能", "経路", "接続", "公開", "対象", "設定", "利用", "可能", "必要",
}


@dataclass(frozen=True)
class Proposal:
    proposal_id: str
    series: str
    title: str
    effect: str
    cost: str
    purpose: str
    path: str


@dataclass(frozen=True)
class CandidatePair:
    relationship: str
    score: float
    title_similarity: float
    purpose_similarity: float
    shared_terms: list[str]
    left: Proposal
    right: Proposal


def _first_purpose_paragraph(text: str) -> str:
    match = PURPOSE_RE.search(text)
    if not match:
        return ""
    for paragraph in re.split(r"\n\s*\n", match.group(1).strip()):
        cleaned = " ".join(line.strip().lstrip("- ") for line in paragraph.splitlines())
        if cleaned and not cleaned.startswith("###"):
            return cleaned[:700]
    return ""


def load_proposals(root: Path) -> tuple[list[Proposal], list[str]]:
    planned = root / "docs" / "planned"
    proposals: list[Proposal] = []
    warnings: list[str] = []
    if not planned.is_dir():
        return proposals, [f"planned directory not found: {planned}"]

    for path in sorted(planned.glob("MILESTONE_*.md")):
        match = SERIES_RE.match(path.name)
        if not match:
            continue
        series, number = match.groups()
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            warnings.append(f"could not read {path.relative_to(root).as_posix()}: {error}")
            continue

        title_match = TITLE_RE.search(text)
        if not title_match:
            warnings.append(f"missing title: {path.relative_to(root).as_posix()}")
            continue
        priority_match = PRIORITY_RE.search(text)
        if not priority_match:
            warnings.append(f"missing effect/cost metadata: {path.relative_to(root).as_posix()}")

        proposals.append(Proposal(
            proposal_id=f"{series.upper()}{int(number):02d}",
            series=series.upper(),
            title=title_match.group(1).strip(),
            effect=priority_match.group(1).strip() if priority_match else "",
            cost=priority_match.group(2).strip() if priority_match else "",
            purpose=_first_purpose_paragraph(text),
            path=path.relative_to(root).as_posix(),
        ))
    return proposals, warnings


def terms(text: str) -> set[str]:
    normalized = text.casefold()
    found = set(LATIN_TOKEN_RE.findall(normalized))
    for run in CJK_RUN_RE.findall(normalized):
        found.update(
            run[index:index + 2]
            for index in range(len(run) - 1)
            if run[index:index + 2] not in STOP_BIGRAMS
        )
    return found


def cosine_similarity(left: set[str], right: set[str], idf: dict[str, float]) -> float:
    if not left or not right:
        return 0.0
    left_weights = {term: idf[term] for term in left}
    right_weights = {term: idf[term] for term in right}
    shared = left.keys() & right.keys()
    dot = sum(left_weights[term] * right_weights[term] for term in shared)
    left_norm = math.sqrt(sum(weight * weight for weight in left_weights.values()))
    right_norm = math.sqrt(sum(weight * weight for weight in right_weights.values()))
    if left_norm == 0.0 or right_norm == 0.0:
        return 0.0
    return dot / (left_norm * right_norm)


def rank_candidates(proposals: list[Proposal], min_score: float) -> list[CandidatePair]:
    token_cache = {
        proposal.proposal_id: (
            terms(proposal.title),
            terms(proposal.purpose),
        )
        for proposal in proposals
    }
    document_frequency: dict[str, int] = {}
    for title_terms, purpose_terms in token_cache.values():
        for term in title_terms | purpose_terms:
            document_frequency[term] = document_frequency.get(term, 0) + 1
    document_count = max(len(proposals), 1)
    idf = {
        term: math.log((document_count + 1) / (frequency + 1)) + 1.0
        for term, frequency in document_frequency.items()
    }

    ranked: list[CandidatePair] = []
    for left, right in combinations(proposals, 2):
        left_title, left_purpose = token_cache[left.proposal_id]
        right_title, right_purpose = token_cache[right.proposal_id]
        title_score = cosine_similarity(left_title, right_title, idf)
        purpose_score = cosine_similarity(left_purpose, right_purpose, idf)
        score = 0.72 * title_score + 0.28 * purpose_score
        if score < min_score:
            continue
        shared = sorted((left_title & right_title) | (left_purpose & right_purpose))
        ranked.append(CandidatePair(
            relationship="within-series" if left.series == right.series else "cross-series",
            score=score,
            title_similarity=title_score,
            purpose_similarity=purpose_score,
            shared_terms=sorted(shared, key=lambda term: (-idf[term], term))[:12],
            left=left,
            right=right,
        ))
    return sorted(ranked, key=lambda item: (-item.score, item.left.proposal_id, item.right.proposal_id))


def to_markdown(proposals: list[Proposal], pairs: list[CandidatePair], warnings: list[str], min_score: float) -> str:
    lines = [
        "# Backlog overlap review candidates",
        "",
        f"- Proposals scanned: {len(proposals)}",
        f"- Candidate pairs: {len(pairs)} (minimum score {min_score:.2f})",
        f"- Within-series / cross-series: "
        f"{sum(pair.relationship == 'within-series' for pair in pairs)} / "
        f"{sum(pair.relationship == 'cross-series' for pair in pairs)}",
        "- Series: NFP / DAW / VPO",
        "",
        "> Similarity ranks review candidates only; it does not decide whether two proposals are duplicates.",
        "",
    ]
    if pairs:
        lines.extend([
            "| Score | Scope | Pair | Title / purpose | Effect / cost | Shared terms | Sources |",
            "|---:|---|---|---|---|---|---|",
        ])
        for pair in pairs:
            left, right = pair.left, pair.right
            similarity = f"{pair.title_similarity:.2f} / {pair.purpose_similarity:.2f}"
            metadata = f"{left.effect}/{left.cost} · {right.effect}/{right.cost}"
            terms_text = ", ".join(pair.shared_terms) or "—"
            sources = f"`{left.path}` · `{right.path}`"
            lines.append(
                f"| {pair.score:.3f} | {pair.relationship} | {left.proposal_id} ↔ {right.proposal_id} "
                f"({left.title} ↔ {right.title}) | {similarity} | {metadata} | {terms_text} | {sources} |"
            )
    else:
        lines.append("No pairs met the threshold. Lower `--min-score` to see more review candidates.")
    if warnings:
        lines.extend(["", "## Input warnings", ""])
        lines.extend(f"- {warning}" for warning in warnings)
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="ArtifactStudio repository root")
    parser.add_argument("--min-score", type=float, default=0.18,
                        help="minimum weighted similarity from 0 to 1 (default: 0.18)")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    parser.add_argument("--output", default="", help="optional output file; otherwise print to stdout")
    args = parser.parse_args()
    if not 0.0 <= args.min_score <= 1.0:
        parser.error("--min-score must be between 0 and 1")

    root = Path(args.root).resolve()
    proposals, warnings = load_proposals(root)
    pairs = rank_candidates(proposals, args.min_score)
    if args.format == "json":
        output = json.dumps({
            "root": str(root),
            "scanned_count": len(proposals),
            "series_counts": {
                series: sum(proposal.series == series for proposal in proposals)
                for series in ("NFP", "DAW", "VPO")
            },
            "minimum_score": args.min_score,
            "candidate_pair_count": len(pairs),
            "within_series_pair_count": sum(pair.relationship == "within-series" for pair in pairs),
            "cross_series_pair_count": sum(pair.relationship == "cross-series" for pair in pairs),
            "review_only": True,
            "warnings": warnings,
            "candidates": [asdict(pair) for pair in pairs],
        }, ensure_ascii=False, indent=2) + "\n"
    else:
        output = to_markdown(proposals, pairs, warnings, args.min_score)

    if args.output:
        output_path = Path(args.output)
        if not output_path.is_absolute():
            output_path = root / output_path
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(output, encoding="utf-8", newline="\n")
    else:
        print(output, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
