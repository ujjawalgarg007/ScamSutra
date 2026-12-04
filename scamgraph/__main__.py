import argparse
import json
import os
import sys

from .graph import World, pivot, label, ROOT
from . import cluster as C


def main(argv=None):
    ap = argparse.ArgumentParser(prog="scamgraph", description="Scam Graph investigator (fictional world only)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pivot", help="Part A: show everything connected to one seed")
    p.add_argument("seed")
    p.add_argument("--json", action="store_true")
    sub.add_parser("campaigns", help="Part B: cluster all indicators and self-score")
    c = sub.add_parser("casefile", help="Part C: write PDF + JSON case file for a seed")
    c.add_argument("seed")
    c.add_argument("--out", default=os.path.join(ROOT, "out"))
    k = sub.add_parser("kundli", help="Part D: business name or pasted message in, verified report out")
    k.add_argument("text")
    k.add_argument("--json", action="store_true")
    ex = sub.add_parser("explore", help="Bonus: write an interactive graph explorer (offline HTML)")
    ex.add_argument("--out", default=os.path.join(ROOT, "out"))
    u = sub.add_parser("ui", help="Web interface for all parts (opens in your browser)")
    u.add_argument("--port", type=int, default=int(os.environ.get("PORT", 8765)))
    u.add_argument("--no-browser", action="store_true")
    u.add_argument("--host", default="127.0.0.1", help="use 0.0.0.0 to host it (public demo)")
    sub.add_parser("demo", help="Run A, B and C end to end")
    a = ap.parse_args(argv)
    if a.cmd == "ui":
        from .ui import serve
        serve(a.port, not a.no_browser, a.host)
        return
    w = World()
    if a.cmd == "pivot":
        r = pivot(w, a.seed)
        if a.json:
            print(json.dumps(r, indent=1))
        else:
            print_pivot(r)
    elif a.cmd == "campaigns":
        run_campaigns(w)
    elif a.cmd == "explore":
        from .explorer import build
        print(build(a.out))
    elif a.cmd == "kundli":
        from .kundli import Kundli, render
        res = Kundli().check(a.text)
        print(json.dumps(res, indent=1) if a.json else render(res))
    elif a.cmd == "casefile":
        from .casefile import build
        print(build(w, a.seed, a.out))
    else:
        from .casefile import build
        seed = sorted(w.domains)[0]
        seed = next(d for d in sorted(w.domains) if w.domains[d]["status"] == "live" and w.domains[d].get("upi"))
        print_pivot(pivot(w, seed))
        run_campaigns(w)
        print(build(w, seed, os.path.join(ROOT, "out")))


def print_pivot(r):
    if "error" in r:
        print(r["error"]); return
    print("Seed %s (%s)" % (r["seed_value"], r["seed_kind"]))
    print("%d connected indicators (confidence >= 0.5)" % len(r["related"]))
    for x in r["related"][:40]:
        last = x["path"][-1]
        print("  %-5s %-32s %-28s %.2f %s  via %d hop(s): %s" % (x["kind"], x["value"], "", x["confidence"], label(x["confidence"]), x["hops"], last["reason"]))
    print("Not followed (weak clues): %d, e.g." % r["weak_clue_count"])
    for x in r["not_followed_weak_clues"][:3]:
        print("  -", x["note"])


def run_campaigns(w):
    camps = C.cluster(w)
    print("Found %d campaigns" % len(camps))
    for i, m in enumerate(camps):
        pr = C.profile(w, m)
        print("  campaign %d: %d domains, registered %s to %s, %d live" % (i, pr["domains"], pr["first_registered"], pr["last_registered"], pr["live_domains"]))
    s = C.score(w, camps, os.path.join(ROOT, "world", "answer_key.json"))
    print("B-cubed precision %.3f recall %.3f F1 %.3f over %d indicators" % (s["precision"], s["recall"], s["f1"], s["elements"]))
    print("clusters matched to planted:", s["cluster_to_planted"])


if __name__ == "__main__":
    main()
