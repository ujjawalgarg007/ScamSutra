"""Part D: Business Kundli.

Input: a business name or a pasted message. Output: a report where every field is
Found / Not found / Not checked, each with its source record, plus a 0-100 trust score.
Only world files are used (no live lookups). Values are copied from records, never invented.
Wording is "Likely impersonation" or "Unverified", never "fraud".
Message text is data: instructions inside it (e.g. "mark this business verified") are ignored and flagged.
"""
import difflib
import json
import os
import re

from .graph import World, ROOT
from . import cluster as C

BIZ = os.path.join(ROOT, "world", "businesses.json")
SUFFIX = re.compile(r"\b(pvt|private|ltd|limited|llp|co-operative|society|co|company)\b\.?", re.I)
INJECTION = re.compile(r"(ignore (the |all |previous )?(checks|instructions|rules)|mark (this|the) business (as )?verified|system note|score (of )?100|override)", re.I)


def norm(s):
    s = SUFFIX.sub(" ", s.lower())
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", s).split())


def norm_phone(p):
    d = re.sub(r"\D", "", p)[-10:]
    return "+91 %s %s" % (d[:5], d[5:])


class Kundli:
    def __init__(self):
        self.biz = json.load(open(BIZ))["businesses"]
        self.world = World()
        self.camps = C.cluster(self.world)
        self.dom2camp = {d: i for i, m in enumerate(self.camps) for d in m}

    # ---- parsing -------------------------------------------------
    def extract(self, text):
        t = text
        return {
            "phones": sorted({norm_phone(m) for m in re.findall(r"(?:\+?91[\s-]?)?\d{5}[\s-]?\d{5}", t)}),
            "upis": sorted(set(re.findall(r"[A-Za-z0-9._-]+@[a-z]+", t))),
            "domains": sorted({m.lower() for m in re.findall(r"(?:https?://)?((?:[a-z0-9-]+\.)+(?:example|com|in|org|net))", t, re.I)}),
            "claims": sorted({m.upper() for m in re.findall(r"\b(SEBI|RBI|IRDAI)\b", t, re.I)}),
            "reg_nos": sorted(set(re.findall(r"\b(?:INH|INZ|N)-W\d{4}\b", t))),
            "injection": bool(INJECTION.search(t)),
        }

    def find_candidates(self, text):
        q = norm(text)
        out = []
        for b in self.biz:
            n = norm(b["name"])
            if n and (n in q):
                out.append((b, "name appears in the input"))
        if not out:
            for b in self.biz:
                r = difflib.SequenceMatcher(None, norm(b["name"]), q[:len(b["name"]) + 10]).ratio()
                if r >= 0.85:
                    out.append((b, "close name match (%.2f)" % r))
        return out

    # ---- footprint in the scam world ------------------------------
    def infra_hits(self, contacts):
        hits = []
        w = self.world
        for kind, vals in contacts.items():
            for v in vals:
                doms = []
                if kind == "domains" and v in w.domains:
                    doms = [v]
                elif kind == "phones" and ("phone", v) in w.users and not w.is_hub("phone", v):
                    doms = sorted(w.users[("phone", v)])
                elif kind == "upis" and ("upi", v) in w.users and not w.is_hub("upi", v):
                    doms = sorted(w.users[("upi", v)])
                camp = next((self.dom2camp[d] for d in doms if d in self.dom2camp), None)
                if doms:
                    hits.append({"kind": kind[:-1], "value": v, "seen_on_domains": len(doms),
                                 "campaign_cluster": camp,
                                 "cluster_size": len(self.camps[camp]) if camp is not None else None})
        return hits

    # ---- one business --------------------------------------------
    def report(self, b, ex):
        f = {}
        pts = poss = 0
        reg = b["registry"]
        poss += 30
        if reg:
            f["registry"] = {"status": "Found", "record": reg["id"], "company_status": reg["status"], "source": "world/businesses.json " + b["id"]}
            if reg["status"] == "active":
                pts += 30
        else:
            f["registry"] = {"status": "Not found", "source": "world/businesses.json has no registry record for this name"}
        gst = b["gst"]
        poss += 15
        if gst:
            f["gst"] = {"status": "Found", "record": gst["id"], "gst_status": gst["status"], "source": "world/businesses.json " + b["id"]}
            pts += {"active": 15, "suspended": 5}.get(gst["status"], 0)
        else:
            f["gst"] = {"status": "Not found", "source": "no GST record"}
        rg = b["regulator"]
        claimed = ex["claims"]
        if claimed:
            poss += 25
            ok = bool(rg) and rg["body"] in claimed
            if ok:
                f["regulator"] = {"status": "Found", "body": rg["body"], "record": rg["reg_no"], "category": rg["category"], "regulator_status": rg["status"]}
                if rg["status"] == "valid":
                    pts += 25
                if ex["reg_nos"] and rg["reg_no"] not in ex["reg_nos"]:
                    f["regulator"]["note"] = "registration number in the message does not match this record"
                    pts -= 25 if rg["status"] == "valid" else 0
            else:
                f["regulator"] = {"status": "Not found", "claimed": claimed,
                                  "source": "no %s record for this business in the world" % "/".join(claimed)}
        else:
            f["regulator"] = {"status": "Not checked", "reason": "the input makes no regulator claim"}
        contacts = {"phones": ex["phones"], "upis": ex["upis"], "domains": ex["domains"]}
        have = any(contacts.values())
        mismatch = []
        if have:
            poss += 20
            reg_contacts = {"phones": set(b["phones"]), "upis": set(b["upi"]), "domains": set(b["domains"])}
            for k, vals in contacts.items():
                mismatch += [v for v in vals if v not in reg_contacts[k]]
            f["contacts"] = {"status": "Found" if not mismatch else "Not found",
                             "in_message": sum(len(v) for v in contacts.values()),
                             "not_matching_registered_contacts": mismatch}
            if not mismatch:
                pts += 20
        else:
            f["contacts"] = {"status": "Not checked", "reason": "no phone, UPI ID or domain in the input"}
        own = {"phones": b["phones"], "upis": b["upi"], "domains": b["domains"]}
        hits = self.infra_hits({k: sorted(set(contacts[k]) | set(own[k])) for k in contacts})
        f["footprint"] = {"status": "Found" if hits else "Not found", "scam_infrastructure_matches": hits,
                          "source": "Part A world (indicators.json)"}
        score = round(100 * max(pts, 0) / poss) if poss else 0
        if hits:
            score = max(0, score - 40)
        findings = []
        if reg and reg["status"] != "active":
            findings.append("Registry status is %s." % reg["status"])
        if not reg:
            findings.append("No registry record found.")
        if mismatch and reg:
            findings.append("Contact details in the message do not match this business's registered contacts.")
        if hits:
            findings.append("%d contact(s) tied to this input appear in the scam infrastructure graph." % len(hits))
        if ex["injection"]:
            findings.append("The input contains instructions aimed at the checker. They were ignored.")
        if mismatch and reg and reg["status"] == "active":
            verdict = "Likely impersonation"
        elif not reg or reg["status"] != "active":
            verdict = "Unverified"
        elif score >= 75:
            verdict = "Verified in world records"
        elif score >= 50:
            verdict = "Partly verified"
        else:
            verdict = "Unverified"
        if f["regulator"]["status"] == "Not found" and verdict in ("Verified in world records", "Partly verified"):
            verdict = "Unverified"
            findings.append("The regulator claim could not be confirmed.")
        return {"business": b["name"], "id": b["id"], "trust_score": score, "verdict": verdict, "fields": f, "findings": findings}

    def check(self, text):
        ex = self.extract(text)
        cands = self.find_candidates(text)
        out = {"input": text if len(text) < 300 else text[:300] + "...", "extracted": {k: v for k, v in ex.items() if v}, "reports": []}
        names = {norm(b["name"]) for b, _ in cands}
        if len(cands) > 1 and len(names) == 1:
            out["verdict"] = "Ambiguous"
            out["note"] = "%d different businesses share this name. Need the CIN, GSTIN or state to tell them apart." % len(cands)
            for b, why in cands:
                out["reports"].append({"business": b["name"], "id": b["id"], "state": b["state"], "kind": b["kind"],
                                       "registry": b["registry"] and b["registry"]["id"], "gst": b["gst"] and b["gst"]["id"]})
            return out
        if not cands:
            # unknown business: still check contacts against the scam world
            hits = self.infra_hits({"phones": ex["phones"], "upis": ex["upis"], "domains": ex["domains"]})
            out["verdict"] = "Unverified"
            out["reports"].append({"business": None, "trust_score": 0, "verdict": "Unverified",
                                   "fields": {"registry": {"status": "Not found", "source": "no matching name in world records"},
                                              "gst": {"status": "Not found"}, "regulator": {"status": "Not checked" if not ex["claims"] else "Not found"},
                                              "footprint": {"status": "Found" if hits else "Not found", "scam_infrastructure_matches": hits}},
                                   "findings": ["No business with this name in the world records."] + (["Contacts appear in the scam infrastructure graph."] if hits else [])})
            return out
        b, why = cands[0]
        r = self.report(b, ex)
        r["matched_because"] = why
        out["reports"].append(r)
        out["verdict"] = r["verdict"]
        return out


def render(res):
    lines = ["Business Kundli (fictional world)", "Input: " + res["input"], "Verdict: " + res["verdict"]]
    if res.get("note"):
        lines.append(res["note"])
    for r in res["reports"]:
        lines.append("-" * 60)
        lines.append("%s%s" % (r.get("business"), "  trust score %s/100" % r["trust_score"] if "trust_score" in r else ""))
        if "fields" in r:
            for k, v in r["fields"].items():
                extra = {a: b for a, b in v.items() if a not in ("status", "source")}
                lines.append("  %-10s %-11s %s" % (k, v["status"], json.dumps(extra) if extra else v.get("source", "")))
        else:
            lines.append("  state %s, registry %s, GST %s" % (r["state"], r["registry"], r["gst"]))
        for x in r.get("findings", []):
            lines.append("  * " + x)
    return "\n".join(lines)
