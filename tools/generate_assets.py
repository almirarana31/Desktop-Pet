"""Compile hand-authored pixel matrices into transparent PNG sprites."""
import json
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "src" / "pocket_companion" / "assets"
SIZE = 48
ART = json.loads((ROOT / "pixel_matrices.json").read_text(encoding="utf-8"))
PALETTE = {
    "K": "#211b22", "P": "#dda576", "S": "#ffe3b7", "I": "#e593a4",
    "E": "#493b4e", "N": "#9d596a", "G": "#f3c75d", "H": "#e87599",
    "T": "#72a9a8", "Z": "#8d70ae", "W": "#fff9eb",
}
STATES = {
    "idle": (3, 670), "blink": (2, 180), "sit": (2, 660), "walk": (4, 120),
    "run": (4, 85), "sleep": (2, 650), "eat": (3, 190), "play": (4, 145),
    "happy": (3, 160), "stretch": (3, 270), "drag": (2, 330), "affection": (3, 220),
    "focus": (2, 650), "bored": (2, 550), "bashful": (2, 270),
    "investigate": (3, 240), "trick": (3, 145), "wag": (2, 260),
    "twitch": (2, 230), "yawn": (3, 270),
}
HEART = [".HH.HH.", "HHHHHHH", ".HHHHH.", "..HHH..", "...H..."]
SPARK = ["..G..", "..G..", "GGGGG", "..G..", "..G.."]


def pose(species, state, frame):
    art = ART[species]
    canvas = [["."] * SIZE for _ in range(SIZE)]

    def stamp(rows, x, y):
        for dy, row in enumerate(rows):
            for dx, token in enumerate(row):
                if token != ".":
                    assert 0 <= x + dx < SIZE and 0 <= y + dy < SIZE, (species, state, frame, x, y)
                    canvas[y + dy][x + dx] = token

    resting = state in ("sleep", "stretch")
    stride = (0, 1, 0, -1)[frame] if state in ("walk", "run") else 0
    lift = 4 if state == "drag" else 3 if state in ("trick", "happy") and frame == 1 else 0
    bx = 16 if species != "bunny" else 17
    by = (27 if resting else 26) - lift
    hx = (11 if species != "bunny" else 13) + (1 if state == "investigate" and frame == 1 else 0)
    hy = by - (13 if species != "bunny" else 18)
    hy += (2 if state == "sleep" else int(state in ("idle", "walk", "run", "twitch") and frame % 2))
    if state == "stretch":
        hx -= 2
        hy += 1
    tx = bx + (11 if species != "bunny" else 8)
    ty = by + (1 if species == "bunny" else -2)
    tail = art["tail_alt"] if frame % 2 and state not in ("sleep", "sit") else art["tail"]
    stamp(tail, tx, ty)
    stamp(art["body"], bx, by)
    if not resting:
        paw = art["foot"]
        stamp(paw, bx + 1 + stride * (2 if state == "run" else 1), by + 6)
        stamp(paw, bx + (5 if state == "sit" else 7) - stride, by + 6 - int(state == "run" and frame % 2))
    head = art["head"]
    if species == "bunny" and state == "twitch" and frame == 1:
        head = head.copy()
        head[0] = "....KK........KK..."
        head[1] = "...KPK......KPK...."
    stamp(head, hx, hy)

    eyes = [(hx + x, hy + y) for x, y in art["eyes"]]
    shut = state in ("sleep", "bashful", "affection") or (state == "blink" and frame == 0) or (
        state == "idle" and frame == 2) or (state in ("happy", "yawn") and frame == 1)
    if shut:
        for x, y in eyes:
            stamp(["PP", "KK"], x, y)
        eyes = []
    if state == "yawn" and frame == 1:
        stamp([".KK.", "KHHK", ".KK."], hx + 9, hy + (15 if species == "bunny" else 10))
    if state == "eat":
        stamp([".GG.", "GWWG", ".GG."], hx + 4 + frame % 2, by + 5 - frame)
    if state == "play":
        stamp([".KKK.", "KTWTK", "KTTTK", ".KKK."], 39, by + 5 - frame % 2 * 3)
    if state == "happy":
        stamp(SPARK, 6, hy + 4 - frame % 2)
    if state in ("affection", "bashful"):
        stamp(HEART, 4, hy + 3 - frame)
    if state == "sleep":
        stamp(["ZZZ", "..Z", ".Z.", "ZZZ"], 36 + frame, 12 - frame * 2)
    if state == "focus":
        stamp(["KKKKKKKKK", "KWWTWWTWK", "KKKKKKKKK"], 18, by + 7)
    if state == "investigate":
        stamp([".KK.", "KTTK", "KWTK", ".KK.", "...K"], 37, by - frame)
    if state == "trick":
        stamp(SPARK, 5 + frame, hy + 4)

    points = {}
    body_points = {"neck", "chest", "back", "body"}
    for name, (x, y, *scale) in art["points"].items():
        ox, oy = (bx, by) if name in body_points else (tx, ty) if name == "tail" else (hx, hy)
        if name == "neck":
            y = 1 + int(state == "sleep")
        points[name] = [ox + x, oy + y, scale[0] if scale else 1]
    points.update(eye_marks=eyes, pattern_origin=[hx, hy + (7 if species == "bunny" else 0)])
    if species == "dog":
        points["nose"] = [hx + 10, hy + 9]
    return canvas, points


def png(canvas):
    def chunk(kind, contents):
        return struct.pack(">I", len(contents)) + kind + contents + struct.pack(">I", zlib.crc32(kind + contents))

    colors = {key: bytes.fromhex(rgb[1:] + "ff") for key, rgb in PALETTE.items()}
    colors["."] = bytes(4)
    rows = b"".join(b"\0" + b"".join(colors[token] for token in row) for row in canvas)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows))
            + chunk(b"IEND", b""))


def main():
    (ROOT / "sprites").mkdir(parents=True, exist_ok=True)
    icon = png(pose("cat", "idle", 0)[0])
    ico_header = struct.pack("<HHH", 0, 1, 1)
    ico_entry = struct.pack("<BBBBHHII", SIZE, SIZE, 0, 0, 1, 32, len(icon), 22)
    (ROOT / "companion.ico").write_bytes(ico_header + ico_entry + icon)
    manifest = {"anchor": [24, 34], "canvas": SIZE, "states": {}}
    for state, (count, duration) in STATES.items():
        poses, paths = {}, {}
        for species in ART:
            poses[species], paths[species] = [], []
            for index in range(count):
                grid, points = pose(species, state, index)
                prefix = "" if species == "cat" else f"{species}_"
                key = f"sprites/{prefix}{state}_{index}.png"
                (ROOT / key).write_bytes(png(grid))
                paths[species].append(key)
                poses[species].append(points)
        manifest["states"][state] = {
            "frames": paths.pop("cat"), "species": paths, "duration_ms": duration, "attachments": poses,
        }
    (ROOT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
