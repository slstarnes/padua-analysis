"""Check current outputs after rebuilding. Does not hardcode any club totals."""

import json
import math
from collections import Counter

from analyze import ROOT, load, read

d = json.loads((ROOT / "output/analysis.json").read_text(encoding="utf8"))
for mode in ["slots", "covers", "first"]:
    lists, books, audit = load(ROOT / "data", mode)
    assert d[mode]["lists"] == lists and d[mode]["books"] == books
    if mode == "covers":
        assert len(audit) == len(read(ROOT / "output/audit.csv"))
    x = d[mode]
    ids = x["lists"]
    assert len(x["pairs"]) == math.comb(len(ids), 2)
    for e in x["pairs"]:
        assert set(ids[e["u"]]) & set(ids[e["v"]]) == set(e["shared"])
        assert 0 <= e["score"] <= 1
    for u, picks in ids.items():
        rec = x["recs"][u]
        assert len(rec) == min(
            3, len({b["author"] for k, b in books.items() if b["ok"] and k not in picks})
        )
        assert len(set(books[r["book"]]["author"] for r in rec)) == len(rec)
        for r in rec:
            assert r["book"] not in picks and r["book"] in ids[r["via"]] and books[r["book"]]["ok"]
            assert all(books[r["book"]]["title"] not in books[b]["members"] for b in picks)
    for net in x["net"].values():
        assert set(net["xy"]) == set(ids)
        assert all(
            math.dist(net["xy"][u], net["xy"][v]) >= 40 for u in ids for v in ids if u < v
        ), "Crowded layout"
    print(mode, len(ids), "lists checked")
print("List lengths:", Counter(map(len, lists.values())))
