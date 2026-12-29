"""Run with Python 3.10+. All inputs are local, including the editable metadata."""

import argparse
import csv
import json
import math
import unicodedata
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

from add_usernames import add_usernames
from component_layout import component_layout

ROOT = Path(__file__).resolve().parent
WEIGHTS = dict(books=0.5, authors=0.2, genres=0.2, eras=0.1)


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(path, rows, fields):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def key(t, a):
    return tuple(" ".join(unicodedata.normalize("NFC", s).casefold().split()) for s in (t, a))


def load(folder, mode="slots"):
    catalog = {key(r["title"], r["author"]): r for r in read(folder.parent / "catalog.csv")}
    lists, books, audit, seen = defaultdict(list), {}, [], {}
    slots = set()
    for r in read(folder / "verified.csv"):
        uid, t, a = (r[k].strip() for k in ("User ID", "Title", "Author"))
        if not all((uid, t, a, r["Slot"])):
            raise ValueError(r)
        item = catalog.get(key(t, a), {})
        slot = (uid, r["Slot"])
        if mode == "first" and slot in slots:
            continue
        slots.add(slot)
        grouped = r["Group"] and mode == "slots"
        title = r["Group"] if grouped else t
        bid = seen.setdefault(key(title, a), f"B{len(seen) + 1:03}")
        book = books.setdefault(
            bid,
            dict(
                title=title,
                author=a,
                genre=item.get("genre", ""),
                year=int(item["year"]) if item.get("year") else None,
                ok=True,
                members=[],
            ),
        )
        if grouped:
            if t not in book["members"]:
                book["members"].append(t)

            if item.get("year"):
                year = int(item["year"])
                if book["year"] is None or year < book["year"]:
                    book["year"] = year
        if bid not in lists[uid]:
            lists[uid].append(bid)
        audit.append(
            dict(
                reader=uid,
                slot=r["Slot"],
                group=r["Group"],
                book=bid,
                title=t,
                author=a,
                year=item.get("year", ""),
                genre=item.get("genre", ""),
                source=r["Source"],
                reference=item.get("reference", ""),
            )
        )
    return dict(sorted(lists.items())), books, audit


def era(y):
    return (
        "Before 2000"
        if y < 2000
        else "2000–09"
        if y < 2010
        else "2010–19"
        if y < 2020
        else str(y)
        if y >= 2025
        else "2020–24"
    )


def profile(ids, books):
    known = [books[b] for b in ids if books[b]["ok"]]
    return dict(
        books=Counter(ids),
        authors=Counter(set(b["author"] for b in known)),
        genres=Counter(b["genre"] for b in known if b["genre"]),
        eras=Counter(era(b["year"]) for b in known if b["year"]),
    )


def compare(x, y):
    # Dice for sets and count profiles. pairs_for adjusts the author term.
    parts = {}
    for field in WEIGHTS:
        a, b = x[field], y[field]
        parts[field] = 2 * sum((a & b).values()) / max(1, sum(a.values()) + sum(b.values()))
    return parts


def pairs_for(lists, books):
    profiles = {u: profile(ids, books) for u, ids in lists.items()}
    pairs = []
    for u, v in combinations(lists, 2):
        x, y = profiles[u], profiles[v]
        common = sorted(x["books"] & y["books"])
        authors = sorted(
            (x["authors"] & y["authors"]).keys() - {books[b]["author"] for b in common}
        )
        parts = compare(x, y)
        parts["authors"] = 2 * len(authors) / max(1, len(x["authors"]) + len(y["authors"]))
        score = sum(WEIGHTS[k] * p for k, p in parts.items())
        pairs.append(
            dict(
                u=u,
                v=v,
                shared=common,
                other=authors,
                score=round(score, 6),
                **{k: round(p, 6) for k, p in parts.items()},
            )
        )
    return pairs


def recommend(lists, books, pairs, fans, already):
    affinity = {(p["u"], p["v"]): p["score"] for p in pairs}
    result = {}
    for u, ids in lists.items():
        x = profile(ids, books)
        options = []
        for b, item in books.items():
            if (
                key(item["title"], item["author"]) in already[u]
                or b in ids
                or item["members"]
                or any(item["title"] in books[j]["members"] for j in ids)
                or not fans[b]
            ):
                continue
            near = max(sorted(fans[b]), key=lambda v: affinity[tuple(sorted((u, v)))])
            match = affinity[tuple(sorted((u, near)))]
            author = item["author"] in x["authors"]
            count = x["genres"][item["genre"]]
            period = item["year"] and era(item["year"]) in x["eras"]
            score = match + 0.25 * author + 0.15 * count / len(ids) + 0.04 * bool(period)
            tags = []
            if author:
                tags.append("same author")
            if count:
                tags.append(item["genre"].lower() + " match")
            if period:
                tags.append("same era")
            options.append(dict(book=b, via=near, reason=" · ".join(tags), score=round(score, 6)))
        chosen = []
        for opt in sorted(
            options, key=lambda o: (-o["score"], books[o["book"]]["title"], o["book"])
        ):
            if all(books[c["book"]]["author"] != books[opt["book"]]["author"] for c in chosen):
                chosen.append(opt)
            if len(chosen) == 3:
                break
        result[u] = chosen
    return result


def layout(nodes, edges):
    """Deterministic spring layout. Isolates get their own row."""
    active = set(v for e in edges for v in e[:2])
    ids = [u for u in nodes if u in active]
    rest = [u for u in nodes if u not in active]
    p = {
        u: complex(300, 240) + 195 * complex(math.cos(i * 2.4), math.sin(i * 2.4))
        for i, u in enumerate(ids)
    }
    for step in range(440):
        forces = {u: (complex(300, 240) - p[u]) * 0.18 for u in ids}
        for u, v in combinations(ids, 2):
            d = p[u] - p[v] or 1j
            f = d / abs(d) * (900 / abs(d) + max(0, 61 - abs(d)) * 4)
            forces[u] += f
            forces[v] -= f
        for u, v, w in edges:
            f = (p[u] - p[v]) * 0.22 * w
            forces[u] -= f
            forces[v] += f
        for u, f in forces.items():
            q = p[u] + f * min(0.25, (13 - step * 0.029) / max(0.001, abs(f)))
            p[u] = complex(min(565, max(35, q.real)), min(440, max(35, q.imag)))
    for i, u in enumerate(rest):
        p[u] = complex(40 + 65 * (i % 9), 505 + 65 * (i // 9))
    return {k: [round(z.real, 2), round(z.imag, 2)] for k, z in p.items()}


def analyze(lists, books, already):
    fans = {b: [u for u in lists if b in lists[u]] for b in books}
    pairs = pairs_for(lists, books)
    pos = {}
    for mode in ("titles", "authors", "taste"):
        links = []
        for i, p in enumerate(pairs):
            if p["shared"] or (mode == "authors" and p["other"]):
                links.append(i)
        if mode == "taste":
            links = sorted(
                {
                    max(
                        (
                            i
                            for i, p in enumerate(pairs)
                            if u in (p["u"], p["v"]) and p["score"] > 0
                        ),
                        key=lambda i: pairs[i]["score"],
                        default=-1,
                    )
                    for u in lists
                }
                - {-1}
            )
        edges = [
            (pairs[i]["u"], pairs[i]["v"], 1 + min(2, len(pairs[i]["shared"]) * 0.55))
            for i in links
        ]
        pos[mode] = dict(
            xy=component_layout(lists, edges) if mode == "taste" else layout(lists, edges),
            links=links,
        )
    return dict(
        lists=lists,
        fans=fans,
        pairs=pairs,
        net=pos,
        recs=recommend(lists, books, pairs, fans, already),
    )


def main(folder, out, year):
    out.mkdir(exist_ok=True, parents=True)
    # reconcile(folder,out)
    data = dict(year=year, weights=WEIGHTS)
    already = defaultdict(set)
    for r in read(folder / "verified.csv"):
        already[r["User ID"]].add(key(r["Title"], r["Author"]))
    for mode in ["slots", "covers", "first"]:
        lists, books, audit = load(folder, mode)
        if mode == "covers":
            write(out / "audit.csv", audit, list(audit[0]))
        write(
            out / f"{mode}_picks.csv",
            [
                dict(reader=u, book=b, title=books[b]["title"], author=books[b]["author"])
                for u, ids in lists.items()
                for b in ids
            ],
            ["reader", "book", "title", "author"],
        )
        d = data[mode] = analyze(lists, books, already)
        d["books"] = books
        flat = [
            dict(p, shared=" | ".join(p["shared"]), other=" | ".join(p["other"]))
            for p in d["pairs"]
        ]
        write(
            out / f"{mode}_pairs.csv",
            flat,
            ["u", "v", "shared", "other", "score", "books", "authors", "genres", "eras"],
        )
        recs = [
            dict(
                reader=u,
                rank=i,
                **r,
                title=books[r["book"]]["title"],
                author=books[r["book"]]["author"],
            )
            for u, opts in d["recs"].items()
            for i, r in enumerate(opts, 1)
        ]
        write(
            out / f"{mode}_recommendations.csv",
            recs,
            ["reader", "rank", "book", "title", "author", "via", "reason", "score"],
        )
        print(
            mode,
            len(d["lists"]),
            sum(map(len, d["lists"].values())),
            len(books),
            Counter(map(len, d["fans"].values())),
            {k: len(x["links"]) for k, x in d["net"].items()},
        )
    payload = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).replace(
        "<", r"\u003c"
    )
    (out / "analysis.json").write_text(payload, encoding="utf8")
    template = (ROOT / "report.html.in").read_text(encoding="utf8")
    (out / "ReadingClub.html").write_text(template.replace("__DATA__", payload), encoding="utf8")
    add_usernames(out / "ReadingClub.html", folder / "mapping.csv")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=ROOT / "data")
    ap.add_argument("--out", type=Path, default=ROOT / "output")
    ap.add_argument("--year", type=int, default=2026)
    args = ap.parse_args()
    main(args.data, args.out, args.year)
