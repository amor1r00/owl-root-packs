#!/usr/bin/env python3
"""owl_backdrop: moving backdrops for OWL ROOT, written in Python.

    from owl_backdrop import Scene
    s = Scene("مجرة", name_en="Galaxy")
    s.point((0, 0, 0), colour="accent", size=2)
    s.move(0, "spin", "y", 0.1)
    s.save("galaxy.owlpack", id="you.galaxy", publisher="You")

A backdrop is only data: points with a place, a colour and a letter, and movements chosen from a
list. The application draws it. No code of yours runs there. The guide is beside this
file, in English and Arabic, and galaxy.py is a whole example.

    python3 owl_backdrop.py check galaxy.owlpack     what is wrong with a file, and where

One file, plain Python 3.8 or newer, nothing to install. The application and the store hold
backdrops to the same limits (src/lib/theme/backdrop/scene.ts and file.ts).
"""
import base64
import json
import math
import re
import struct
import sys

# The letters a point can be. Their order is the format: it never changes, it only grows.
GLYPHS = "01{}[]<>/\\$#&*+=;:._-abcdefghijklmnopqrstuvwxyz23456789@~|%!?,()"
ANY = 255
MOST_POINTS, GROUPS, MOST_WORDS, LARGEST = 60_000, 8, 64, 2 * 1024 * 1024
# How much of the world a letter of size 1 covers: letters `step` apart close a surface at size step / CELL.
CELL = 0.0283
ID = re.compile(r"(?!owlroot\.)[a-z0-9][a-z0-9-]{0,39}\.[a-z0-9][a-z0-9-]{0,39}\Z")
PART = re.compile(r"[a-z0-9][a-z0-9-]{0,39}\Z")
VERSION = re.compile(r"(0|[1-9]\d{0,4})\.(0|[1-9]\d{0,4})\.(0|[1-9]\d{0,4})\Z")
HIDDEN = re.compile("[\u0000-\u001f\u007f-\u009f\u2028-\u202e\u2066-\u2069\ufeff]")
VIEW = {"far": (0.3, 40), "x": (-20, 20), "y": (-20, 20), "tilt": (-1.6, 1.6), "birth": (0.5, 12), "fog": (1, 200), "wide": (0.3, 6), "covers": (0.3, 20)}
FLAGS = ("sides", "solid")
PARTS = {
    "sea": {"height": (-2, 2), "length": (0, 20), "speed": (0, 3)}, "flow": {"seconds": (2, 600)}, "blink": {"speed": (0, 2)},
    "typed": {"seconds": (2, 600)}, "scan": {"seconds": (2, 600), "height": (0, 10)},
}


def number(v, low, high):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and low <= v <= high


def group_ok(g):
    return isinstance(g, int) and not isinstance(g, bool) and 0 <= g < GROUPS


def move_ok(step):
    """A movement with the values it needs, none so quick that it troubles the eye."""
    if not isinstance(step, (list, tuple)) or not step:
        return False
    name, v = step[0], list(step[1:])
    axis, n = bool(v) and v[0] in ("x", "y", "z"), len(v)
    if name == "turn":
        return n == 2 and axis and number(v[1], -10, 10)
    if name == "shift":
        return n == 3 and all(number(x, -100, 100) for x in v)
    if name == "spin":
        return n in (2, 3) and axis and number(v[1], -2, 2) and all(number(x, -100, 100) for x in v[2:])
    if name == "sway":
        return n in (3, 4) and axis and number(v[1], -3.2, 3.2) and number(v[2], -3, 3) and abs(v[1] * v[2]) <= 2 and all(number(x, -10, 10) for x in v[3:])
    if name == "fall":
        return n in (2, 3) and number(v[0], -100, 100) and number(v[1], 3, 600) and all(number(x, -100, 100) for x in v[2:])
    if name == "march":
        return n == 4 and all(number(x, -100, 100) for x in v[:3]) and number(v[3], 2, 600)
    return name == "beat" and n == 2 and number(v[0], -0.2, 0.2) and number(v[1], 0, 2)


def rgb(colour):
    """(red, green, blue) from 0 to 1, from "#rrggbb" or three numbers."""
    if isinstance(colour, str):
        if not re.match(r"#[0-9a-fA-F]{6}\Z", colour):
            raise ValueError(f"{colour!r} is not a colour: use #rrggbb, three numbers from 0 to 1, or accent")
        return tuple(int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5))
    if len(colour) != 3:
        raise ValueError("a colour is three numbers from 0 to 1")
    return tuple(min(1.0, max(0.0, float(c))) for c in colour)


class Scene:
    """One backdrop. The viewer stands at z = far and looks at the middle: x goes right, y up, and z
    toward the viewer. What is between -1.5 and 1.5 is seen well."""

    def __init__(self, name, name_en=None, part="scene"):
        self.name, self.name_en, self.part = name, name_en, part
        self.points, self.moves, self.extra, self.words, self.word_group = [], {}, {}, [], None
        self.look, self.accent, self.plain = {}, set(), set()

    def point(self, at, colour="accent", size=1.0, strength=1.0, letter=None, group=0, normal=None, light=1.0, white=0.0):
        """A letter at a place. `letter`: one of GLYPHS; None is any. `normal`: which way the surface
        looks, so it is lit and hides what is behind it; None is loose dust. With colour="accent" the
        point takes the colour of the user's theme: `light` darkens it, `white` whitens it."""
        self._add(at, colour, size, strength, ANY if letter is None else self._letter(letter), group, normal, light, white, None)

    def travel(self, start, end, bend=(0, 0, 0), turn=0.0, **more):
        """A point on its way from one place to another, over and over. `bend`: how far the way bows
        out in the middle. `turn`: how far along it begins, 0 to 1. Its group is the one of flow()."""
        more.setdefault("group", 1)
        letter = more.pop("letter", None)
        self._add(end, more.pop("colour", "accent"), more.pop("size", 1.0), more.pop("strength", 1.0), ANY if letter is None else self._letter(letter), more.pop("group"), None, more.pop("light", 1.0), more.pop("white", 0.0), (*start, *bend, turn % 1))
        if more:
            raise TypeError(f"travel() does not know {', '.join(more)}")

    def text(self, line, at, size=2.0, typed=False, **more):
        """A line of GLYPHS that faces the viewer. `typed`: its letters appear one after the other
        (see typed())."""
        shown = [c for c in line if c != " "]
        n = 0
        for i, c in enumerate(line):
            if c == " ":
                continue
            place = (at[0] + i * size * CELL * 0.58, at[1], at[2])
            if typed:
                self._add(place, more.get("colour", "accent"), size, more.get("strength", 1.5), self._letter(c), more.get("group", 2), (0, 0, 1), more.get("light", 1.0), more.get("white", 0.0), (0, 0, 0, 0, 0, 0, n / max(1, len(shown))))
            else:
                self.point(place, size=size, letter=c, normal=(0, 0, 1), **more)
            n += 1

    def word(self, word, at, size=8.0, colour="accent", strength=1.5, group=7, normal=(0, 0, 1), light=1.0, white=0.0):
        """A whole word, in any language: joined scripts such as Arabic are written right. All words
        of a scene are in one group."""
        if not word or len(word) > 24 or HIDDEN.search(word):
            raise ValueError(f"{word!r}: a word has 1 to 24 characters, none of them hidden")
        if self.word_group not in (None, group):
            raise ValueError("all words of a scene are in one group")
        self.word_group = group
        if word not in self.words:
            if len(self.words) == MOST_WORDS:
                raise ValueError(f"a scene has at most {MOST_WORDS} different words")
            self.words.append(word)
        self._add(at, colour, size, strength, self.words.index(word), group, normal, light, white, None)

    def move(self, group, *step):
        """Adds a movement to a group: ("spin", "y", 0.1), ("sway", "y", 0.3, 0.4), ("shift", x, y, z),
        ("turn", "x", angle), ("fall", height, seconds), ("march", x, y, z, seconds), ("beat", 0.05, 1)."""
        if not group_ok(group) or not move_ok(step):
            raise ValueError(f"{step!r} is not a movement the application knows, or it is too quick")
        self.moves.setdefault(group, []).append(list(step))

    def view(self, **more):
        """far, x, y, tilt, birth, sides, solid, fog, wide, covers: see the guide."""
        for k, v in more.items():
            if not (k in VIEW and number(v, *VIEW[k]) or k in FLAGS and isinstance(v, bool)):
                raise ValueError(f"view: {k}={v!r}")
        self.look.update(more)

    def follow(self, *groups, turn=None, shift=None):
        """These groups look at the pointer, by turning (radians) or by moving."""
        if not groups or not all(map(group_ok, groups)) or (turn is not None and not number(turn, -1.6, 1.6)) or (shift is not None and not number(shift, -1, 1)):
            raise ValueError("follow: groups 0 to 7, turn up to 1.6, shift up to 1")
        self.extra["follow"] = {"groups": list(groups), **({} if turn is None else {"turn": turn}), **({} if shift is None else {"shift": shift})}

    def sea(self, group, height, length, speed):
        self._part("sea", group, height=height, length=length, speed=speed)

    def flow(self, group, seconds):
        self._part("flow", group, seconds=seconds)

    def blink(self, group, speed):
        self._part("blink", group, speed=speed)

    def typed(self, group, seconds):
        self._part("typed", group, seconds=seconds)

    def scan(self, group, seconds, height):
        self._part("scan", group, seconds=seconds, height=height)

    def _part(self, name, group, **values):
        if not group_ok(group) or not all(number(v, *PARTS[name][k]) for k, v in values.items()):
            raise ValueError(f"{name}: {values}; allowed: {PARTS[name]}")
        self.extra[name] = {"group": group, **values}

    @staticmethod
    def _letter(c):
        at = GLYPHS.find(c) if isinstance(c, str) and len(c) == 1 else -1
        if at < 0:
            raise ValueError(f"{c!r} is not one of the letters: {GLYPHS}. For other scripts use word()")
        return at

    def _add(self, at, colour, size, strength, letter, group, normal, light, white, way):
        if not group_ok(group):
            raise ValueError("a group is a whole number from 0 to 7")
        if len(self.points) == MOST_POINTS:
            raise ValueError(f"a scene has at most {MOST_POINTS} points")
        if colour == "accent":
            self.accent.add(group)
            colour = (min(1.0, max(0.0, light)), min(1.0, max(0.0, white)), 0.0)
        else:
            self.plain.add(group)
            colour = rgb(colour)
        if normal is not None:
            long = math.sqrt(sum(v * v for v in normal)) or 1
            normal = tuple(v / long for v in normal)
        self.points.append((tuple(map(float, at)), colour, float(size), float(strength), letter, group, normal, way))

    def backdrop(self):
        """The scene as it stands in a pack, for whoever writes it in another language:

        points  base64 of 16 bytes for each point, little-endian: x, y, z in thousandths (3 int16);
                red, green, blue, 0 to 255, or light, white, 0 in a group of `accent`; strength in
                hundredths; size in tenths; the letter's place in GLYPHS, 255 for any; the group;
                the normal, -127 to 127 (3 int8), all 0 for loose dust.
        ways    only with flow or typed: 14 bytes for each point of their groups, in the same order:
                where its way ends and how it bends, in thousandths (6 int16), and `turn`, 0 to
                65535 (uint16).
        accent  the groups that take the colour of the user's theme.
        view, move, words, sea, flow, blink, typed, scan, follow: as the methods above name them."""
        both = self.accent & self.plain
        if both:
            raise ValueError(f"group {min(both)} holds points in the accent colour and in other colours. Use two groups")
        ways = {self.extra[k]["group"] for k in ("flow", "typed") if k in self.extra}
        out, far = bytearray(), bytearray()
        short = lambda v: min(32767, max(-32768, round(v * 1000)))
        byte = lambda v: min(255, max(0, round(v)))
        for at, colour, size, strength, letter, group, normal, way in self.points:
            out += struct.pack("<3h3B2B2B3b", *map(short, at), *(byte(c * 255) for c in colour), byte(strength * 100), byte(size * 10), letter, group, *(round(v * 127) for v in normal or (0, 0, 0)))
            if group in ways:
                way = way or (*at, 0, 0, 0, 0)
                far += struct.pack("<6hH", *map(short, way[:6]), round(way[6] * 65535))
        b = {"id": self.part, "name": self.name, **({"name_en": self.name_en} if self.name_en else {}), "points": base64.b64encode(bytes(out)).decode()}
        if far:
            b["ways"] = base64.b64encode(bytes(far)).decode()
        if self.accent:
            b["accent"] = sorted(self.accent)
        if self.look:
            b["view"] = self.look
        if self.moves:
            b["move"] = [{"group": g, "steps": s} for g, s in sorted(self.moves.items())]
        if self.words:
            b["words"] = {"group": self.word_group, "list": self.words}
        return {**b, **self.extra}

    def save(self, path, id, publisher, version="1.0.0", about_ar=None, about_en=None, more=()):
        """Writes a pack. `more`: other scenes for the same pack, each with a `part` of its own."""
        pack = {"format": "owlroot-pack", "version": 1, "engine": 2, "id": id, "packVersion": version, "name": self.name, **({"name_en": self.name_en} if self.name_en else {}),
                **({"description_ar": about_ar} if about_ar else {}), **({"description_en": about_en} if about_en else {}), "publisher": publisher, "backdrops": [s.backdrop() for s in (self, *more)]}
        text = json.dumps(pack, ensure_ascii=False, separators=(",", ":")) + "\n"
        wrong = problems(text)
        if wrong:
            raise ValueError("\n".join(wrong))
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        return path


def problems(text):
    """Everything wrong with a pack of backdrops, each with its place. An empty list is a good one."""
    if len(text.encode()) > LARGEST:
        return ["the file is larger than 2 MiB: use fewer points"]
    try:
        p = json.loads(text)
    except ValueError as e:
        return [f"not JSON: {e}"]
    if not isinstance(p, dict) or p.get("format") != "owlroot-pack":
        return ['"format" is "owlroot-pack"']
    out = []
    label = lambda v, most=48: isinstance(v, str) and 0 < len(v) <= most and v == v.strip() and not HIDDEN.search(v)
    known = {"format", "version", "engine", "id", "packVersion", "name", "name_en", "description_ar", "description_en", "publisher", "backdrops"}
    out += [f"/{k}: a pack of backdrops has no such field" for k in p.keys() - known]
    if p.get("version") != 1 or p.get("engine") != 2:
        out.append('"version" is 1 and "engine" is 2')
    if not ID.match(str(p.get("id"))):
        out.append('/id: publisher.name, in small letters, digits and "-"')
    if not VERSION.match(str(p.get("packVersion"))):
        out.append("/packVersion: three numbers, such as 1.0.0")
    for k in ("name", "publisher", "name_en"):
        if (k != "name_en" or k in p) and (not label(p.get(k)) or re.search("[<>]", p[k])):
            out.append(f"/{k}: 1 to 48 characters on one line, without < or >")
    for k in ("description_ar", "description_en"):
        if k in p and not label(p[k], 2000):
            out.append(f"/{k}: one line, up to 2000 characters")
    all_of = p.get("backdrops")
    if not isinstance(all_of, list) or not 1 <= len(all_of) <= 8:
        return out + ["/backdrops: 1 to 8 scenes"]
    seen = set()
    for i, b in enumerate(all_of):
        if not isinstance(b, dict):
            out.append(f"/backdrops/{i}: not a scene")
            continue
        if b.get("id") in seen:
            out.append(f"/backdrops/{i}/id: used twice")
        seen.add(str(b.get("id")))
        if not PART.match(str(b.get("id"))) or any((k in b or k == "name") and (not label(b.get(k)) or re.search("[<>]", b[k])) for k in ("name", "name_en")):
            out.append(f"/backdrops/{i}: id in small letters, and a name of 1 to 48 characters")
        out += [f"/backdrops/{i}{w}" for w in scene_problems(b)]
    return out


def records(text, size):
    if not isinstance(text, str) or not re.match(r"[A-Za-z0-9+/]+={0,2}\Z", text):
        return None
    try:
        raw = base64.b64decode(text, validate=True)
    except ValueError:
        return None
    return raw if raw and len(raw) % size == 0 else None


def scene_problems(b):
    out = [f"/{k}: no such field" for k in b.keys() - {"id", "name", "name_en", "points", "ways", "accent", "view", "move", "follow", "words", *PARTS}]
    raw = records(b.get("points"), 16)
    if raw is None or len(raw) // 16 > MOST_POINTS:
        return out + [f"/points: 1 to {MOST_POINTS} records of 16 bytes in base64"]
    for name, rules in PARTS.items():
        part = b.get(name)
        if part is not None and not (isinstance(part, dict) and set(part) == {"group", *rules} and group_ok(part["group"]) and all(number(part[k], *r) for k, r in rules.items())):
            out.append(f"/{name}: group, " + ", ".join(f"{k} {lo} to {hi}" for k, (lo, hi) in rules.items()))
    words = b.get("words")
    if words is not None and not (isinstance(words, dict) and set(words) == {"group", "list"} and group_ok(words["group"]) and isinstance(words["list"], list) and 0 < len(words["list"]) <= MOST_WORDS
                                  and all(isinstance(w, str) and 0 < len(w) <= 24 and w == w.strip() and not HIDDEN.search(w) and not re.search("[<>]", w) for w in words["list"])):
        out.append(f"/words: a group, and up to {MOST_WORDS} words of up to 24 characters")
        words = None
    look = b.get("view", {})
    if not isinstance(look, dict) or not all(k in VIEW and number(v, *VIEW[k]) or k in FLAGS and isinstance(v, bool) for k, v in look.items()):
        out.append("/view: a value that is not known, or is out of range")
    moves = b.get("move", [])
    if not isinstance(moves, list) or not all(isinstance(m, dict) and set(m) == {"group", "steps"} and group_ok(m["group"]) and isinstance(m["steps"], list) and 0 < len(m["steps"]) <= 8 and all(map(move_ok, m["steps"])) for m in moves):
        out.append("/move: a movement that is not known, or is too quick")
    follow = b.get("follow")
    if follow is not None and not (isinstance(follow, dict) and set(follow) <= {"groups", "turn", "shift"} and isinstance(follow.get("groups"), list) and follow["groups"] and all(map(group_ok, follow["groups"]))
                                   and number(follow.get("turn", 0), -1.6, 1.6) and number(follow.get("shift", 0), -1, 1)):
        out.append("/follow: groups, turn up to 1.6, shift up to 1")
    if "accent" in b and not (isinstance(b["accent"], list) and len(b["accent"]) <= GROUPS and all(map(group_ok, b["accent"]))):
        out.append("/accent: a list of groups")
    if out:
        return out
    ways = {b[k]["group"] for k in ("flow", "typed") if k in b}
    need = 0
    for i in range(len(raw) // 16):
        *_, strength, size, letter, group, _x, _y, _z = struct.unpack_from("<3h3B2B2B3b", raw, i * 16)
        word = bool(words) and group == words["group"]
        if group >= GROUPS:
            return [f"/points: point {i} is in group {group}; there are {GROUPS}"]
        if word and letter >= len(words["list"]) or not word and letter != ANY and letter >= len(GLYPHS):
            return [f"/points: point {i} has a letter that does not exist"]
        if not 0 < size <= (255 if word else 120) or strength > 200:
            return [f"/points: point {i}: size up to {30 if word else 12}, strength up to 2"]
        need += group in ways
    far = records(b.get("ways"), 14) if "ways" in b else b""
    if far is None or len(far) != need * 14:
        out.append("/ways: 14 bytes for each point of the groups of flow and typed")
    return out


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "check":
        sys.exit(__doc__)
    with open(sys.argv[2], encoding="utf-8") as f:
        found = problems(f.read())
    print("\n".join(found) or "Good. The application and the store accept this file.")
    sys.exit(1 if found else 0)
