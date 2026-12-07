"""Report uninterrupted overlap intervals in output-frame coordinates."""


def overlap_intervals(start, end, bounds_at):
    """Return half-open intervals for two visible, axis-aligned rectangles."""
    intervals = []
    run_start = None
    for frame in range(start, end):
        first, second = bounds_at(frame)
        if overlaps(first, second):
            if run_start is None:
                run_start = frame
        elif run_start is not None:
            intervals.append([run_start, frame])
            run_start = None
    if run_start is not None:
        intervals.append([run_start, end])
    return intervals


def overlaps(first, second):
    if first is None or second is None:
        return False
    ax, ay, ar, ab = first
    bx, by, br, bb = second
    return max(ax, bx) < min(ar, br) and max(ay, by) < min(ab, bb)


def demo_preflight(project, timing, portrait_title_x=124):
    """Exercise two synthetic layout evaluations at the retimed title entrance."""
    composition = next(comp for comp in project["compositions"] if comp["id"] == timing["compositionId"])
    title = next((layer for layer in composition["layers"] if layer["id"] == timing["preflightTitleLayerId"]), None)
    if title is None:
        raise ValueError("検査対象の商品名レイヤーが見つかりません。")
    title_start, title_end = title["inPoint"], title["outPoint"]
    diagnostics = []
    for variant, initial_right, speed, title_x in (
        ("16:9", 80, 2, 124),
        ("9:16", 100, 4, portrait_title_x),
    ):
        def bounds_at(frame):
            offset = frame - title_start
            right = initial_right + offset * speed
            product = (right - 120, 0, right, 80) if offset < 8 else None
            return product, (title_x, 0, title_x + 96, 80)

        diagnostics.append({
            "variant": variant,
            "layers": ["product", title["id"]],
            "overlaps": overlap_intervals(title_start, title_end, bounds_at),
        })
    return diagnostics
