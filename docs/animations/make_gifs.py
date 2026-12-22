"""Three illustrative animations of the planner, on a small made-up example.

1. shortest_path.gif  - dynamic programming over the departure days of one couple
2. consolidation.gif  - the needs of that couple, before and after planning
3. smoothing.gif      - one plant: delivery days spread over the week at equal cost

Nothing here comes from the case data: the needs, loads and profiles are invented
to show the mechanics. Requires Pillow. Usage: python docs/animations/make_gifs.py
"""

from __future__ import annotations

import sys
from itertools import pairwise, product
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 960, 540
WHITE = (255, 255, 255)
INK = (40, 40, 40)
MUTED = (130, 130, 130)
LIGHT = (225, 225, 225)
ORANGE = (244, 114, 48)  # being evaluated / moving
BLUE = (37, 125, 224)  # chosen
BLUE_LIGHT = (204, 227, 253)
FORBIDDEN = (190, 190, 190)
NOTE = "Illustrative example, not case data"
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

# ---------------------------------------------------------------- shared example
CAPACITY = 10  # load units per truck
MAX_ADVANCE = 7  # days a need may leave early
NEEDS = [(1, 3), (2, 4), (4, 5), (8, 3), (9, 2), (11, 4)]  # (due day, load)
DEPARTURES = [0, 3, 7, 10]  # Mondays and Thursdays of two weeks: profile {Mon, Thu}


def font(size: int) -> ImageFont.ImageFont:
    return ImageFont.load_default(size=size)


def plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("s" if n != 1 else "")


def trucks_for(load: int) -> int:
    return -(-load // CAPACITY)


def edge(i: int, j: int):
    """Needs covered by leaving on departure i until departure j (j = len means end)."""
    start = DEPARTURES[i]
    stop = DEPARTURES[j] if j < len(DEPARTURES) else 10**9
    covered = [(t, w) for t, w in NEEDS if start <= t < stop]
    if not covered:
        return None
    advance = max(t - start for t, _ in covered)
    load = sum(w for _, w in covered)
    return {
        "needs": covered,
        "allowed": advance <= MAX_ADVANCE,
        "trucks": trucks_for(load),
        "early": sum(t - start for t, _ in covered),
        "load": load,
    }


def shortest_path():
    """F(j) in lexicographic order (trucks, days early); returns F, best predecessor, path."""
    m = len(DEPARTURES)
    first_due = min(t for t, _ in NEEDS)
    F = {j: (0, 0) for j in range(m) if DEPARTURES[j] <= first_due}
    best = {}
    for j in range(1, m + 1):
        for i in range(j):
            e = edge(i, j)
            if i in F and e and e["allowed"]:
                cand = (F[i][0] + e["trucks"], F[i][1] + e["early"])
                if j not in F or cand < F[j]:
                    F[j], best[j] = cand, i
    path, node = [m], m
    while node in best:
        node = best[node]
        path.append(node)
    return F, best, path[::-1]


def save(frames, durations, path: Path) -> None:
    pal = [f.convert("P", palette=Image.ADAPTIVE, colors=48) for f in frames]
    pal[0].save(path, save_all=True, append_images=pal[1:], duration=durations, loop=0, optimize=True)
    print(f"{path.name}: {path.stat().st_size / 1e6:.2f} MB, {len(frames)} frames")


def frame_base(title: str, caption: str) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    image = Image.new("RGB", (WIDTH, HEIGHT), WHITE)
    draw = ImageDraw.Draw(image)
    draw.text((30, 22), title, fill=INK, font=font(20))
    draw.text((30, 50), NOTE, fill=MUTED, font=font(13))
    draw.line([(30, HEIGHT - 62), (WIDTH - 30, HEIGHT - 62)], fill=LIGHT)
    draw.text((30, HEIGHT - 46), caption, fill=INK, font=font(16))
    return image, draw


# ---------------------------------------------------------------- 1. shortest path
X0, DAY_W, AXIS_Y = 70, 58, 330


def day_x(day: float) -> float:
    return X0 + day * DAY_W


def node_x(j: int) -> float:
    return day_x(DEPARTURES[j]) if j < len(DEPARTURES) else day_x(13.3)


def draw_timeline(draw) -> None:
    draw.line([(day_x(-0.4), AXIS_Y), (day_x(13.6), AXIS_Y)], fill=MUTED, width=2)
    for d in range(14):
        x = day_x(d)
        weekend = d % 7 >= 5
        draw.text((x, AXIS_Y + 14), DAYS[d % 7], fill=LIGHT if weekend else MUTED, font=font(12), anchor="ma")
    draw.text((day_x(0), AXIS_Y + 32), "week 1", fill=MUTED, font=font(12))
    draw.text((day_x(7), AXIS_Y + 32), "week 2", fill=MUTED, font=font(12))
    # Needs: a bar at the due date, height proportional to the load.
    for t, w in NEEDS:
        x = day_x(t)
        draw.rectangle([x - 9, AXIS_Y + 56, x + 9, AXIS_Y + 56 + 9 * w], fill=BLUE_LIGHT, outline=BLUE)
        draw.text((x, AXIS_Y + 60 + 9 * w), f"{w}", fill=INK, font=font(12), anchor="ma")
    draw.text((day_x(-0.4), AXIS_Y + 56), "needs\n(load,\nby due\ndate)", fill=MUTED, font=font(11), anchor="ra")


def draw_arc(draw, i: int, j: int, colour, width: int, dashed: bool = False, label=None):
    xa, xb = node_x(i), node_x(j)
    h = 26 + (xb - xa) * 0.28
    box = [xa, AXIS_Y - h, xb, AXIS_Y + h]
    if dashed:
        for start in range(180, 360, 12):
            draw.arc(box, start, start + 6, fill=colour, width=width)
    else:
        draw.arc(box, 180, 360, fill=colour, width=width)
    if label:
        draw.text(((xa + xb) / 2, AXIS_Y - h - 6), label, fill=colour, font=font(12), anchor="mb")


def draw_nodes(draw, F_shown: dict, current=None, chosen=()) -> None:
    m = len(DEPARTURES)
    for j in range(m + 1):
        x = node_x(j)
        colour = ORANGE if j == current else (BLUE if j in chosen else INK)
        r = 9
        draw.ellipse([x - r, AXIS_Y - r, x + r, AXIS_Y + r], fill=WHITE, outline=colour, width=3)
        name = "end" if j == m else f"d{j + 1}"
        draw.text((x + 12, AXIS_Y + 3), name, fill=colour, font=font(12))
        if j in F_shown:
            trucks, _early = F_shown[j]
            draw.text((x, AXIS_Y - 190), f"F = {plural(trucks, 'truck')}", fill=colour, font=font(13), anchor="ma")


def gif_shortest_path(out: Path) -> None:
    F, best, path = shortest_path()
    m = len(DEPARTURES)
    title = "One supplier-plant couple, profile {Mon, Thu}: shortest path over departure days"
    frames, durations = [], []
    shown, kept = {0: F[0]}, []

    def snapshot(caption, current=None, trying=None, chosen=(), hold=900):
        image, draw = frame_base(title, caption)
        draw_timeline(draw)
        for i, j in kept:
            draw_arc(draw, i, j, BLUE_LIGHT if not chosen else LIGHT, 2)
        if trying:
            i, j, e = trying
            if e["allowed"]:
                draw_arc(draw, i, j, ORANGE, 3, label=f"{plural(e['trucks'], 'truck')}, load {e['load']}")
            else:
                draw_arc(draw, i, j, FORBIDDEN, 2, dashed=True, label="needs more than 7 days early: no edge")
        for a, b in pairwise(chosen):
            draw_arc(draw, a, b, BLUE, 4)
        draw_nodes(draw, shown, current, chosen)
        frames.append(image)
        durations.append(hold)

    snapshot("Departure days d1..d4 of the profile; each bar is a need at its due date.", hold=2200)
    snapshot("d1 can leave before the first need: F(d1) = 0. Now scan the nodes left to right.", current=0, hold=1800)
    for j in range(1, m + 1):
        for i in range(j):
            e = edge(i, j)
            if e is None or i not in shown:
                continue
            word = "end" if j == m else f"d{j + 1}"
            snapshot(f"Edge d{i + 1} -> {word}: leave on d{i + 1} with every need due before {word}.", current=j, trying=(i, j, e), hold=1300)
        shown[j] = F[j]
        kept.append((best[j], j))
        word = "end" if j == m else f"d{j + 1}"
        trucks, early = F[j]
        snapshot(f"F({word}) = {plural(trucks, 'truck')}, via d{best[j] + 1} (fewest trucks, then fewest days early: {early}).", current=j, hold=1700)
    snapshot("Backtrack from the end: the shortest path is the plan. Thu of week 2 is skipped.", chosen=path, hold=3500)
    save(frames, durations, out / "shortest_path.gif")


# ---------------------------------------------------------------- 2. consolidation
def gif_consolidation(out: Path) -> None:
    _, _, path = shortest_path()
    plan = []
    for a, b in pairwise(path):
        e = edge(a, b)
        plan.append((DEPARTURES[a], e["needs"]))
    title = "Consolidation: the same needs, before and after planning"
    truck_w, truck_h, unit = 88, 120, 11
    top_y, bottom_y = 120, 330

    def truck(draw, x, y, colour, label):
        draw.rectangle([x, y, x + truck_w, y + truck_h], outline=colour, width=3)
        draw.ellipse([x + 10, y + truck_h - 4, x + 30, y + truck_h + 16], fill=INK)
        draw.ellipse([x + truck_w - 30, y + truck_h - 4, x + truck_w - 10, y + truck_h + 16], fill=INK)
        draw.text((x + truck_w / 2, y - 8), label, fill=MUTED, font=font(12), anchor="mb")

    # Positions of each need: before (one truck per due date) and after (planned trucks).
    before = {}
    for k, (t, w) in enumerate(NEEDS):
        x = 60 + k * 140
        before[(t, w)] = (x + 8, top_y + truck_h - 4 - w * unit, w)
    after = {}
    for k, (_day, needs) in enumerate(plan):
        x = 200 + k * 220
        level = 0
        for t, w in needs:
            level += w
            after[(t, w)] = (x + 8, bottom_y + truck_h - 4 - level * unit, w)

    def draw_scene(progress: float, caption: str):
        image, draw = frame_base(title, caption)
        draw.text((30, top_y - 40), "Before: one delivery per due date (6 trucks)", fill=INK, font=font(15))
        draw.text((30, bottom_y - 40), "After: the planned departures (3 trucks)", fill=INK, font=font(15))
        for k, (t, _) in enumerate(NEEDS):
            colour = LIGHT if progress >= 1 else MUTED
            truck(draw, 60 + k * 140, top_y, colour, f"{DAYS[t % 7]} wk{t // 7 + 1}")
        if progress > 0:
            for k, (day, _) in enumerate(plan):
                truck(draw, 200 + k * 220, bottom_y, BLUE, f"{DAYS[day % 7]} wk{day // 7 + 1}")
        for need in NEEDS:
            (xa, ya, w), (xb, yb, _) = before[need], after[need]
            f = min(max(progress, 0), 1)
            f = f * f * (3 - 2 * f)  # ease in-out
            x, y = xa + (xb - xa) * f, ya + (yb - ya) * f
            colour = ORANGE if 0 < progress < 1 else BLUE
            draw.rectangle([x, y, x + truck_w - 16, y + w * unit - 2], fill=colour)
            draw.text((x + (truck_w - 16) / 2, y + w * unit / 2), f"due {DAYS[need[0] % 7]}", fill=WHITE, font=font(11), anchor="mm")
        return image

    frames, durations = [], []
    frames.append(draw_scene(0, "Each truck leaves partly empty: 6 trucks for 21 load units."))
    durations.append(2500)
    for k in range(1, 25):
        frames.append(draw_scene(k / 24, "Needs leave on the planned departure days, up to 7 days early, never late."))
        durations.append(60)
    frames.append(draw_scene(1, f"Same needs, no late delivery: 6 trucks become 3 (capacity {CAPACITY} units per truck)."))
    durations.append(3500)
    save(frames, durations, out / "consolidation.gif")


# ---------------------------------------------------------------- 3. smoothing
COUPLES = {  # equal-cost candidate profiles for each couple of one plant
    "A": [("Mon", "Thu"), ("Tue", "Fri")],
    "B": [("Mon", "Thu"), ("Tue", "Fri")],
    "C": [("Mon",), ("Wed",)],
    "D": [("Mon", "Wed"), ("Tue", "Thu")],
    "E": [("Thu",), ("Fri",), ("Wed",)],
    "F": [("Mon",), ("Tue",)],
}
WEEK = DAYS[:5]
COUPLE_COLOURS = [(37, 125, 224), (244, 114, 48), (0, 184, 148), (242, 166, 0), (238, 127, 172), (106, 76, 226)]


def peak(choice: dict) -> int:
    return max(sum(day in COUPLES[c][choice[c]] for c in COUPLES) for day in WEEK)


def smoothing_steps() -> list[dict]:
    """Choices for L = peak, peak - 1, ...: feasible, with as few changes as possible."""
    names = list(COUPLES)
    all_choices = [dict(zip(names, combo, strict=True)) for combo in product(*[range(len(COUPLES[c])) for c in names])]
    steps = [{c: 0 for c in names}]  # cheapest profiles before smoothing
    while True:
        limit = peak(steps[-1]) - 1
        feasible = [c for c in all_choices if peak(c) <= limit]
        if not feasible:
            return steps
        steps.append(min(feasible, key=lambda c: sum(c[k] != steps[-1][k] for k in names)))


def gif_smoothing(out: Path) -> None:
    steps = smoothing_steps()
    title = "One plant, one week: smoothing the delivery days at equal cost"
    col_w, block_h, base_y = 128, 38, 400
    names = list(COUPLES)

    def slots(choice):
        """(couple, slot index) -> (x, y): each couple has one block per delivery day."""
        out_pos = {}
        for c in names:
            for s, day in enumerate(COUPLES[c][choice[c]]):
                d = WEEK.index(day)
                stack = [k for k in names if day in COUPLES[k][choice[k]]]
                out_pos[(c, s)] = (90 + d * col_w, base_y - (stack.index(c) + 1) * block_h)
        return out_pos

    def scene(a, b, f, caption, limit):
        image, draw = frame_base(title, caption)
        for d, day in enumerate(WEEK):
            x = 90 + d * col_w
            draw.text((x + 50, base_y + 12), day, fill=INK, font=font(15), anchor="ma")
        draw.line([(75, base_y), (90 + 5 * col_w - 20, base_y)], fill=MUTED, width=2)
        pa, pb = slots(a), slots(b)
        for c_idx, c in enumerate(names):
            for s in range(max(len(COUPLES[c][a[c]]), len(COUPLES[c][b[c]]))):
                xa, ya = pa.get((c, s), pb.get((c, s)))
                xb, yb = pb.get((c, s), pa.get((c, s)))
                g = f * f * (3 - 2 * f)
                x, y = xa + (xb - xa) * g, ya + (yb - ya) * g
                moving = (xa, ya) != (xb, yb) and 0 < f < 1
                colour = COUPLE_COLOURS[c_idx]
                draw.rounded_rectangle([x, y + 2, x + 100, y + block_h - 2], radius=4, fill=colour, outline=INK if moving else colour, width=3 if moving else 1)
                draw.text((x + 50, y + block_h / 2), f"couple {c}", fill=WHITE, font=font(13), anchor="mm")
        p = peak(b if f >= 1 else a)
        y_line = base_y - p * block_h
        for x in range(75, 90 + 5 * col_w - 20, 14):
            draw.line([(x, y_line), (x + 7, y_line)], fill=INK, width=2)
        draw.text((90 + 5 * col_w, y_line), f"busiest day: {p} trucks", fill=INK, font=font(14), anchor="lm")
        if limit is not None:
            draw.text((90 + 5 * col_w, y_line + 20), f"constraint: at most {limit}", fill=MUTED, font=font(13), anchor="lm")
        return image

    frames, durations = [], []
    frames.append(scene(steps[0], steps[0], 1.0, "Each couple first takes its cheapest profile: Monday is overloaded.", None))
    durations.append(2600)
    for a, b in pairwise(steps):
        limit = peak(a) - 1
        caption = f"Integer programme with at most {limit} trucks a day: couples switch to an equal-cost profile."
        for k in range(1, 19):
            frames.append(scene(a, b, k / 18, caption, limit))
            durations.append(60)
        frames.append(scene(b, b, 1.0, caption, limit))
        durations.append(1600)
    frames.append(
        scene(
            steps[-1],
            steps[-1],
            1.0,
            f"Busiest day {peak(steps[0])} -> {peak(steps[-1])} trucks; total cost unchanged. One more truck less is infeasible.",
            None,
        )
    )
    durations.append(3500)
    save(frames, durations, out / "smoothing.gif")


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent
    target.mkdir(parents=True, exist_ok=True)
    gif_shortest_path(target)
    gif_consolidation(target)
    gif_smoothing(target)
