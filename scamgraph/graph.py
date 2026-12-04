"""Part A: pivot engine.

Reads world/indicators.json only. Never reads the answer key.
Each domain page "hosts" a set of identifiers. A link between two indicators exists
because they appear together on a domain. Each link type has a reliability, lowered
when the identifier is shared by many domains (a hub), because widely shared things
(shared hosting, resold kits, public collection UPI IDs) say little about who runs a site.
"""
import json
import math
import os
from collections import defaultdict
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORLD = os.path.join(ROOT, "world", "indicators.json")

# base reliability that two domains with the same value are run by the same operation
BASE = {"upi": 0.95, "phone": 0.92, "tracker_id": 0.9, "telegram": 0.9,
        "cert_fp": 0.85, "kit_hash": 0.35, "ip": 0.2}
FIELDS = ["ip", "kit_hash", "cert_fp", "tracker_id", "upi", "phone", "telegram"]
WHY = {
    "upi": "same UPI ID collects payments",
    "phone": "same phone number shown on the page",
    "tracker_id": "same analytics tracking ID",
    "telegram": "same Telegram channel linked",
    "cert_fp": "same TLS certificate fingerprint",
    "kit_hash": "same phishing kit file hash",
    "ip": "same hosting IP address",
}
MIN_CONF = 0.5   # links below this are listed as weak clues and not followed
HUB_DEGREE = {"ip": 6, "kit_hash": 6, "upi": 10, "cert_fp": 14, "phone": 14, "tracker_id": 14, "telegram": 14}


class World:
    def __init__(self, path=WORLD, extra=None):
        with open(path) as f:
            self.data = json.load(f)
        self.domains = {d["domain"]: d for d in self.data["domains"]}
        for d in extra or []:   # user-added domains (web interface upload), same format
            self.domains[d["domain"]] = d
        self.users = defaultdict(set)  # (field, value) -> domains
        for d in self.domains.values():
            for k in FIELDS:
                if d.get(k):
                    self.users[(k, d[k])].add(d["domain"])

    def degree(self, field, value):
        return len(self.users[(field, value)])

    def reliability(self, field, value):
        """Reliability of a link through this identifier, lowered for hubs."""
        deg = self.degree(field, value)
        base = BASE[field]
        if deg > HUB_DEGREE[field]:
            base *= HUB_DEGREE[field] / deg * 0.5
        return base

    def is_hub(self, field, value):
        return self.degree(field, value) > HUB_DEGREE[field]

    def parse(self, seed):
        """Turn a seed string into a node (kind, value) or None."""
        s = seed.strip()
        if s in self.domains:
            return ("domain", s)
        for f in FIELDS:
            if (f, s) in self.users:
                return (f, s)
        low = s.lower().replace(" ", "")
        for (f, v) in self.users:
            if v.lower().replace(" ", "") == low:
                return (f, v)
        return None

    def neighbours(self, node):
        kind, val = node
        out = []
        if kind == "domain":
            d = self.domains[val]
            for f in FIELDS:
                if d.get(f):
                    out.append(((f, d[f]), self.reliability(f, d[f]), "hosted on %s: %s" % (val, WHY[f]), f))
        else:
            for dom in self.users[(kind, val)]:
                out.append((("domain", dom), self.reliability(kind, val), "%s (%s)" % (WHY[kind], val), kind))
        return out


def pivot(world, seed, min_conf=MIN_CONF, max_depth=6):
    """Best-confidence search from a seed. Confidence of a path is the product of its links,
    so each extra hop makes the claim weaker. Weak links (< min_conf) are reported but not followed."""
    node = world.parse(seed)
    if node is None:
        return {"seed": seed, "error": "seed not found in the world"}
    best = {node: (1.0, [])}
    frontier = [node]
    weak = {}
    depth = 0
    while frontier and depth < max_depth:
        depth += 1
        nxt = []
        for cur in frontier:
            conf0, path0 = best[cur]
            for nb, rel, why, field in world.neighbours(cur):
                if nb in best and best[nb][0] >= conf0 * rel:
                    continue
                conf = conf0 * rel
                if rel < min_conf or conf < min_conf:
                    if nb not in best:
                        weak[nb] = (round(conf, 2), "%s -> %s: %s (weak, %d domains share it)" % (
                            cur[1], nb[1], why, world.degree(field, nb[1] if nb[0] != "domain" else cur[1])))
                    continue
                hop = {"from": cur[1], "to": nb[1], "reason": why, "link_confidence": round(rel, 2)}
                best[nb] = (conf, path0 + [hop])
                nxt.append(nb)
        frontier = nxt
    found = []
    for n, (c, p) in best.items():
        if n == node:
            continue
        found.append({"kind": n[0], "value": n[1], "confidence": round(c, 2), "hops": len(p), "path": p})
    found.sort(key=lambda x: (-x["confidence"], x["value"]))
    weak_list = [{"kind": n[0], "value": n[1], "confidence": c, "note": t}
                 for n, (c, t) in weak.items() if n not in best]
    weak_list.sort(key=lambda x: -x["confidence"])
    return {"seed": seed, "seed_kind": node[0], "seed_value": node[1], "related": found,
            "not_followed_weak_clues": weak_list[:15], "weak_clue_count": len(weak_list)}


def label(conf):
    return "High" if conf >= 0.8 else "Medium" if conf >= 0.6 else "Low"
