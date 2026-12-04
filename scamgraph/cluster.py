"""Part B: group every indicator into a campaign and score against the answer key.

Domains are joined when they share strong identifiers (UPI, phone, tracker, Telegram, cert).
Hub identifiers (hosting shared by many unrelated sites, resold kits, public collection UPIs)
never join domains on their own. A domain that only has a single, hub-like tie and was
registered long before the activity window is left alone as "unassigned".
"""
import json
import os
from collections import defaultdict
from datetime import date

from .graph import FIELDS, World, label

STRONG = ["upi", "phone", "tracker_id", "telegram", "cert_fp"]
WINDOW_START = date(2026, 8, 15)  # activity window used as a prior: scam domains are young


def _age_ok(d):
    return date.fromisoformat(d["registered"]) >= WINDOW_START


def cluster(world):
    parent = {d: d for d in world.domains}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for (f, v), doms in world.users.items():
        if f not in STRONG or len(doms) < 2:
            continue
        doms = [d for d in doms if _age_ok(world.domains[d])]
        # a value shared by too many domains is a hub and does not join domains
        if world.is_hub(f, v):
            continue
        for a in doms[1:]:
            parent[find(a)] = find(doms[0])
    groups = defaultdict(list)
    for d in world.domains:
        groups[find(d)].append(d)
    camps = []
    for members in groups.values():
        if len(members) >= 3 and all(_age_ok(world.domains[m]) for m in members):
            camps.append(sorted(members))
    camps.sort(key=lambda m: (-len(m), m[0]))
    return camps


def profile(world, members):
    ds = [world.domains[m] for m in members]
    regs = sorted(d["registered"] for d in ds)

    def top(field):
        c = defaultdict(int)
        for d in ds:
            if d.get(field):
                c[d[field]] += 1
        return sorted(c.items(), key=lambda x: -x[1])

    inds = {f: [v for v, _ in top(f)] for f in STRONG + ["kit_hash"]}
    inds["ip"] = [v for v, _ in top("ip") if not world.is_hub("ip", v)]
    return {
        "domains": len(members), "first_registered": regs[0], "last_registered": regs[-1],
        "live_domains": sum(1 for d in ds if d["status"] == "live"),
        "registrars": [r for r, _ in top("registrar")][:3],
        "identifiers": {k: v for k, v in inds.items() if v},
        "kit_note": "kit is shared with other campaigns" if any(world.is_hub("kit_hash", k) for k in inds.get("kit_hash", [])) else "",
    }


def assign_indicators(world, camps):
    """Map every indicator to a campaign index, or None when it is a hub or unclustered."""
    dom2c = {d: i for i, m in enumerate(camps) for d in m}
    out = {}
    for d, i in dom2c.items():
        out["domain:" + d] = i
    for (f, v), doms in world.users.items():
        if world.is_hub(f, v):
            continue
        cs = {dom2c.get(d) for d in doms}
        if len(cs) == 1 and None not in cs:
            out["%s:%s" % (f, v)] = cs.pop()
    return out


def bcubed(pred, truth):
    """pred, truth: dict element -> cluster id. Unclustered elements must already be unique ids."""
    elems = list(truth)
    pc, tc = defaultdict(set), defaultdict(set)
    for e in elems:
        pc[pred[e]].add(e)
        tc[truth[e]].add(e)
    p = r = 0.0
    for e in elems:
        a, b = pc[pred[e]], tc[truth[e]]
        inter = len(a & b)
        p += inter / len(a)
        r += inter / len(b)
    p, r = p / len(elems), r / len(elems)
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return {"precision": round(p, 4), "recall": round(r, 4), "f1": round(f1, 4), "elements": len(elems)}


def score(world, camps, key_path):
    """The only function that opens the answer key. Used for the self-score, never for clustering."""
    with open(key_path) as f:
        key = json.load(f)["indicator_labels"]
    assign = assign_indicators(world, camps)
    truth, pred = {}, {}
    for ind, lab in key.items():
        truth[ind] = ("singleton", ind) if lab.startswith("decoy") or lab.startswith("shared-kit") else lab
        pred[ind] = ("camp", assign[ind]) if ind in assign else ("singleton", ind)
    res = bcubed(pred, truth)
    # which planted campaign each found cluster matches
    names = {}
    for i, m in enumerate(camps):
        votes = defaultdict(int)
        for d in m:
            votes[key.get("domain:" + d)] += 1
        names[i] = max(votes.items(), key=lambda x: x[1])[0]
    res["clusters_found"] = len(camps)
    res["cluster_to_planted"] = {str(i): names[i] for i in names}
    return res
