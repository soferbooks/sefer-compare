"""Find likely mistakes in one copy of a sefer by comparing it with another copy of the same sefer.

    python compare.py copy.txt other.txt report.html [--thorough]

Files: .txt (a passage a line) or .json ({"text": lists and dictionaries of any depth}, as Sefaria's export).  The
report - .html to read, .csv for a spreadsheet, .json for a program - lists the places in the FIRST copy that look
wrong against the second:

* **word** - one word up to two letters away from the other copy's, where the first copy's form is found nowhere else
  in it and the other form is in it at least twice.  Not listed: full or short spelling alone, final letters, an
  abbreviation, a prefix letter, another word altogether (that is another reading, not a slip).
* **missing** - a passage of 40 words or more that the other copy has and the first lacks, with its text going on both
  before and after (a gap, not a shorter edition), and not found elsewhere in it.

``--thorough`` asks about more: words used twice, words found once, and gaps of 8 words.

These are places to look at, not mistakes: another copy may be another printing with its own girsa.  Read each, and
look at a scan of the print before changing anything.

How: the two copies are lined up by runs of four words found once in each (spelled without ו and י), the longest chain
of them in order; only what lies between two neighbouring runs is compared."""
from __future__ import annotations

import argparse
import csv
import html
import json
import re
from bisect import bisect_left
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

K = 4                 # words in an anchor run
MISSING = 40          # a missing passage is at least this many words
FOUND_MOST = 1        # the first copy's form found at most this often in it (a form the sefer uses is its own)
OTHER_LEAST = 2       # the other copy's form found at least this often in the first (a real word of the sefer, not
                      # a slip of the other copy)
MIN_LETTERS = 3       # words compared have at least this many letters
MIN_WORDS = 200       # shorter texts cannot be lined up safely
MISSING_THOROUGH = 8

_TOKEN = re.compile(r"[א-ת][א-ת֑-ׇ\"'׳״]*[א-ת֑-ׇ]['׳]?|[א-ת]['׳]?")     # (an abbreviation's ׳ kept)
_NIKUD = re.compile(r"[֑-ׇ]")
_FINALS = str.maketrans("ךםןףץ", "כמנפצ")
_TAG = re.compile(r"<[^>]+>")
_QUOTE = re.compile("[\"'׳״]")


def tokens(text: str) -> list[tuple[str, int, int]]:
    """(the word as compared - letters only, final letters as ordinary ones - , start, end) of every Hebrew word; a
    tag's inside is no word."""
    out = []
    for seg in re.finditer(r"[^<]+|<[^>]*>", text):
        if seg.group(0).startswith("<"):
            continue
        for m in _TOKEN.finditer(seg.group(0)):
            w = re.sub(r"[^א-ת]", "", _NIKUD.sub("", m.group(0))).translate(_FINALS)
            if w:
                out.append((w, seg.start() + m.start(), seg.start() + m.end()))
    return out


def _skel(w: str) -> str:
    return w.replace("ו", "").replace("י", "") or "ו"


def anchors(a: list[str], b: list[str]) -> list[tuple[int, int]]:
    """Runs of K words (spelled without ו and י) found once in each list, as (start in a, start in b), the longest
    chain of them in order in both."""
    def runs(ws):
        sk = [_skel(w) for w in ws]
        c, at = Counter(), {}
        for i in range(len(sk) - K + 1):
            g = " ".join(sk[i:i + K])
            c[g] += 1
            at[g] = i
        return {g: at[g] for g, n in c.items() if n == 1}
    ra, rb = runs(a), runs(b)
    pairs = sorted((ra[g], rb[g]) for g in ra.keys() & rb.keys())
    # longest increasing subsequence on the second position (patience sorting)
    tails, tails_at, back = [], [], [-1] * len(pairs)
    for k, (_, j) in enumerate(pairs):
        p = bisect_left(tails, j)
        if p == len(tails):
            tails.append(j)
            tails_at.append(k)
        else:
            tails[p], tails_at[p] = j, k
        back[k] = tails_at[p - 1] if p else -1
    chain, k = [], tails_at[-1] if tails_at else -1
    while k >= 0:
        chain.append(pairs[k])
        k = back[k]
    return chain[::-1]


def gaps(a: list[str], b: list[str]):
    """(a from, a to, b from, b to) for what lies between two neighbouring anchor runs, where something differs; runs
    that overlap alike in both (the same words going on) are no gap, and ones that overlap otherwise are skipped."""
    ch = anchors(a, b)
    out = []
    for (i1, j1), (i2, j2) in zip(ch, ch[1:]):
        ea, eb = i1 + K, j1 + K
        if i2 < ea or j2 < eb:
            continue                     # (overlapping runs: the same text going on, or a repeat - nothing to say)
        if i2 > ea or j2 > eb:
            out.append((ea, i2, eb, j2))
    return out


def _edits(x: str, y: str) -> int:
    """Letters changed, added or left out between two words (stops counting past 3)."""
    if abs(len(x) - len(y)) > 2:
        return 3
    prev = list(range(len(y) + 1))
    for i, cx in enumerate(x, 1):
        cur = [i]
        for j, cy in enumerate(y, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (cx != cy)))
        prev = cur
    return prev[-1]


_PREFIXES = set("והבכלמש")


def _plene(x: str, y: str) -> bool:
    """One word the other with ו / י added or left out only (full and short spelling)."""
    a, b = (x, y) if len(x) <= len(y) else (y, x)
    it = iter(b)
    return all(c in it for c in a) and set(_extra(a, b)) <= {"ו", "י"}


def _extra(a: str, b: str) -> list[str]:
    out, i = [], 0
    for c in b:
        if i < len(a) and a[i] == c:
            i += 1
        else:
            out.append(c)
    return out


def word_difference(x: str, y: str, raw_x: str, raw_y: str, thorough: bool = False) -> bool:
    """Whether the word ``x`` against the other copy's ``y`` is a difference worth asking about: not spelling alone
    (full / short spelling, final letters), not an abbreviation either side, not a prefix letter alone, and at most
    two letters apart (another word altogether is another reading, not a slip)."""
    if _QUOTE.search(raw_x) or _QUOTE.search(raw_y):
        return False
    if len(x) < MIN_LETTERS or len(y) < MIN_LETTERS:
        return False
    if thorough:
        # (only spelling (ו / י added or left out) and a prefix letter are left alone - a ו read as
        #  a י, "יכיל" for "יכול", or a first letter lost, "בית פרים" for "בית אפרים", are asked about)
        if _plene(x, y):
            return False
        if (x[1:] == y and x[0] in _PREFIXES) or (y[1:] == x and y[0] in _PREFIXES):
            return False
        return _edits(x, y) <= 2
    if _skel(x) == _skel(y):
        return False
    if x[1:] == y or y[1:] == x or x[2:] == y or y[2:] == x:
        return False
    return _edits(x, y) <= 2


def _elsewhere(words: list[str], text: str) -> bool:
    """Whether a passage "missing" here is in the first copy after all, somewhere else (moved, or a gloss set apart): two of six pieces of it, six words each, found in it."""
    step = max(1, (len(words) - 6) // 6)
    pieces = [" " + " ".join(words[k:k + 6]) + " " for k in range(0, max(1, len(words) - 6), step)][:6]
    return sum(p in text for p in pieces) >= 2


@dataclass
class Place:
    where: str          # the passage it is in
    kind: str           # "word" | "missing"
    has: str            # the first copy's words ("missing": the words before the gap)
    other: str          # the other copy's
    around: str         # the first copy's text around it
    other_around: str   # the other copy's


def read(path) -> tuple[str, list[str]]:
    """(the text, a passage a line; the name of each line's passage)."""
    path = Path(path)
    raw = path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() != ".json":
        lines = raw.split("\n")
        return raw, [f"line {i + 1}" for i in range(len(lines))]
    data = json.loads(raw)
    lines, names = [], []

    def walk(x, at):
        if isinstance(x, str):
            lines.append(x.replace("\n", " "))
            names.append(":".join(at))
        elif isinstance(x, (list, dict)):
            for k, v in (x.items() if isinstance(x, dict) else ((str(i + 1), v) for i, v in enumerate(x))):
                walk(v, at + [k] if k else at)
    walk(data["text"] if isinstance(data, dict) and "text" in data else data, [])
    return "\n".join(lines), names


def compare(first: str, other: str, names: list[str] | None = None, thorough: bool = False) -> list[Place]:
    """The places where the text ``first`` looks wrong against ``other``, a copy of the same work."""
    found_most, other_least, missing = (2, 0, MISSING_THOROUGH) if thorough else (FOUND_MOST, OTHER_LEAST, MISSING)
    ft, ot = tokens(first), tokens(other)
    fw, ow = [w for w, _, _ in ft], [w for w, _, _ in ot]
    if len(fw) < MIN_WORDS or len(ow) < MIN_WORDS:
        raise ValueError(f"each copy must have at least {MIN_WORDS} Hebrew words")
    count = Counter(fw)
    joined = " " + " ".join(fw) + " "
    starts = [0] + [m.end() for m in re.finditer("\n", first)]
    plain = lambda text, toks, a, b: " ".join(_NIKUD.sub("", text[toks[i][1]:toks[i][2]])
                                              for i in range(max(0, a), min(len(toks), b)))

    def short(a, b):
        """A missing passage's words; of one over 200, its start and end."""
        return plain(other, ot, a, b) if b - a <= 200 else \
            f"{plain(other, ot, a, a + 60)} [... {b - a} words ...] {plain(other, ot, b - 20, b)}"

    def where(at):
        k = bisect_left(starts, at + 1) - 1
        return names[k] if names else f"line {k + 1}"

    out = []
    for fa, fb, oa, ob in gaps(fw, ow):
        nf, no = fb - fa, ob - oa
        if nf == 1 and no == 1:
            x, y = fw[fa], ow[oa]
            has, right = (_NIKUD.sub("", t[k[1]:k[2]]) for t, k in ((first, ft[fa]), (other, ot[oa])))
            if word_difference(x, y, has, right, thorough) and count[x] <= found_most and count[y] >= other_least:
                out.append(Place(where(ft[fa][1]), "word", has, right, plain(first, ft, fa - 6, fa + 7),
                                 plain(other, ot, oa - 6, oa + 7)))
        elif no >= missing and nf <= 2 and not _elsewhere(ow[oa:ob], joined):
            out.append(Place(where(ft[fa - 1][1]), "missing", plain(first, ft, fa - 1, fa), short(oa, ob),
                             plain(first, ft, fa - 6, fb + 7),
                             f"{plain(other, ot, oa - 6, oa)} {short(oa, ob)} {plain(other, ot, ob, ob + 7)}"))
    return out


def same_work(first: str, other: str) -> float:
    """How much of ``first`` was lined up with ``other``, 0 to 1: low = not the same sefer, or put in another order."""
    a, b = [w for w, _, _ in tokens(first)], [w for w, _, _ in tokens(other)]
    ok = set()
    for i, _ in anchors(a, b):
        ok.update(range(i, i + K))
    return len(ok) / max(1, len(a))


PAGE = """<!doctype html><html lang="he" dir="rtl"><meta charset="utf-8"><title>{title}</title><style>
body{{font:18px/1.6 "David Libre",David,"Times New Roman",serif;max-width:900px;margin:2em auto;padding:0 1em}}
article{{border-top:1px solid #ccc;padding:.8em 0}}small{{color:#666}}mark{{background:#ffe08a}}
[dir=ltr]{{font:14px sans-serif}}</style><h1>{title}</h1><p dir="ltr">{n} places to look at. A difference may be
another girsa: read each, and look at the print.</p>{rows}</html>"""


def write(places: list[Place], path, title: str = "") -> None:
    path = Path(path)
    kind = path.suffix.lower()
    if kind == ".json":
        path.write_text(json.dumps([asdict(p) for p in places], ensure_ascii=False, indent=1), encoding="utf-8")
    elif kind == ".csv":
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            out = csv.DictWriter(f, ["where", "kind", "has", "other", "around", "other_around"])
            out.writeheader()
            out.writerows(asdict(p) for p in places)
    else:
        e = html.escape
        mark = lambda text, word: e(text).replace(e(word), f"<mark>{e(word)}</mark>", 1)
        rows = "".join(
            f'<article><small dir="ltr">{e(p.where)} &middot; {p.kind}</small>'
            f'<div>{mark(p.around, p.has)}</div><div>{"חסר: " if p.kind == "missing" else "בעותק השני: "}'
            f'{mark(p.other_around, p.other)}</div></article>' for p in places)
        path.write_text(PAGE.format(title=e(title), n=len(places), rows=rows), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("first", help="the copy to check"), ap.add_argument("other"), ap.add_argument("report")
    ap.add_argument("--thorough", action="store_true")
    a = ap.parse_args()
    (first, names), (other, _) = read(a.first), read(a.other)
    share = same_work(first, other)
    if share < .2:
        print(f"Only {share:.0%} of the words line up: are these the same sefer, in the same order?")
    places = compare(first, other, names, a.thorough)
    write(places, a.report, Path(a.first).stem)
    print(f"{len(places)} places: {sum(p.kind == 'word' for p in places)} words, "
          f"{sum(p.kind == 'missing' for p in places)} missing passages -> {a.report}")


if __name__ == "__main__":
    main()
