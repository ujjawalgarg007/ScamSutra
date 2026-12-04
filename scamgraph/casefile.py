"""Part C: one-click case file (JSON + PDF) for a seed.

The PDF writer is hand-rolled (standard Helvetica, no dependencies) so the tool runs
from a clean start with only Python 3. Text is ASCII on purpose.
Maps infrastructure only. No person is named, located or profiled.
"""
import json
import os
from datetime import date

from . import cluster as C
from .graph import label, pivot

ACTIONS = [
    ("Domain registrars / hosting", "Suspend the live domains listed in section 3 (takedown request with the evidence below)."),
    ("Bank / UPI provider (via NPCI)", "Freeze or flag the UPI IDs listed, and review incoming collect requests."),
    ("Telecom operator", "Block or suspend the phone numbers listed; share them with the Chakshu facility on Sanchar Saathi."),
    ("Police / cyber cell", "File under the National Cyber Crime Reporting Portal (cybercrime.gov.in, helpline 1930) with this pack attached."),
]


def build(world, seed, outdir):
    os.makedirs(outdir, exist_ok=True)
    r = pivot(world, seed)
    if "error" in r:
        return r["error"]
    seed_dom = [r["seed_value"]] if r["seed_kind"] == "domain" else []
    camps = C.cluster(world)
    related_domains = set(seed_dom) | {x["value"] for x in r["related"] if x["kind"] == "domain"}
    camp = next((m for m in camps if related_domains & set(m)), None)
    prof = C.profile(world, camp) if camp else None
    live = sorted(d for d in related_domains if world.domains[d]["status"] == "live")
    ids = {k: sorted({x["value"] for x in r["related"] if x["kind"] == k}) for k in ("upi", "phone", "telegram", "tracker_id", "cert_fp")}
    if r["seed_kind"] != "domain":
        ids.setdefault(r["seed_kind"], [])
        if r["seed_kind"] in ids and r["seed_value"] not in ids[r["seed_kind"]]:
            ids[r["seed_kind"]].append(r["seed_value"])
    timeline = sorted(
        ({"date": world.domains[d]["registered"], "event": "domain registered: %s (%s)" % (d, world.domains[d]["status"])}
         for d in related_domains), key=lambda e: e["date"])
    summary = (
        "Starting from %s, the tool found %d domains that very likely belong to one operation. "
        "They share payment IDs, phone numbers, tracking codes and certificates, and were registered between %s and %s. "
        "The operation moves to fresh domains every few days, so %d of them are still live and are the priority. "
        "Weak clues such as shared hosting were not used to link anything." % (
            seed, len(related_domains), timeline[0]["date"] if timeline else "n/a",
            timeline[-1]["date"] if timeline else "n/a", len(live)))
    evidence = [{"indicator": x["value"], "kind": x["kind"], "confidence": x["confidence"], "rating": label(x["confidence"]),
                 "why": [h["reason"] for h in x["path"]]} for x in r["related"]]
    case = {
        "generated": date.today().isoformat(),
        "world": "fictional (all data made up)",
        "seed": seed,
        "plain_summary": summary,
        "confidence_note": "Links are scored 0 to 1. High >= 0.8, Medium 0.6-0.8, Low below. Findings are leads for investigators, not proof of guilt.",
        "campaign_profile": prof,
        "live_domains_to_act_on": live,
        "identifiers": ids,
        "evidence": evidence,
        "timeline": timeline,
        "who_should_act": [{"who": a, "what": b} for a, b in ACTIONS],
        "weak_clues_not_used": r["not_followed_weak_clues"][:5],
    }
    base = os.path.join(outdir, "casefile_" + "".join(c if c.isalnum() else "_" for c in seed))
    with open(base + ".json", "w") as f:
        json.dump(case, f, indent=1)
    write_pdf(base + ".pdf", case)
    # draft takedown email (bonus), no personal data
    with open(base + "_takedown_draft.txt", "w") as f:
        f.write("Subject: Takedown request - phishing domains (fictional case)\n\n"
                "To the abuse team,\n\nThe following domains host a phishing page and share one payment ID and certificate with other reported sites:\n")
        for d in live[:15]:
            f.write("  - %s\n" % d)
        f.write("\nEvidence is in the attached case file. Please suspend them and tell us the reference.\n")
    return "Wrote %s.pdf and .json (%d domains, %d live)" % (base, len(related_domains), len(live))


def _esc(s):
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _wrap(text, n=92):
    out, line = [], ""
    for w in text.split():
        if len(line) + len(w) + 1 > n:
            out.append(line); line = w
        else:
            line = (line + " " + w).strip()
    if line:
        out.append(line)
    return out


def write_pdf(path, case):
    lines = [("H", "Scam Graph case file"), ("T", "Seed: %s   Generated: %s   (fictional world)" % (case["seed"], case["generated"])), ("T", ""),
             ("H2", "1. Summary"), *[("T", l) for l in _wrap(case["plain_summary"])], ("T", ""),
             ("H2", "2. What to do and who should do it")]
    for a in case["who_should_act"]:
        lines += [("T", "- " + l) for l in _wrap("%s: %s" % (a["who"], a["what"]), 90)]
    lines += [("T", ""), ("H2", "3. Live domains to act on (%d)" % len(case["live_domains_to_act_on"]))]
    lines += [("T", "  " + d) for d in case["live_domains_to_act_on"][:25]]
    lines += [("T", ""), ("H2", "4. Identifiers")]
    for k, v in case["identifiers"].items():
        if v:
            lines += [("T", "- %s: %s" % (k, ", ".join(v[:6])))]
    lines += [("T", ""), ("H2", "5. Evidence (top links, with confidence)")]
    for e in case["evidence"][:25]:
        lines += [("T", ("- " if i == 0 else "    ") + l) for i, l in enumerate(_wrap("%s %s [%s %.2f]: %s" % (e["kind"], e["indicator"], e["rating"], e["confidence"], e["why"][-1]), 100))]
    lines += [("T", ""), ("H2", "6. Timeline")]
    lines += [("T", "%s  %s" % (t["date"], t["event"])) for t in case["timeline"][:30]]
    lines += [("T", ""), ("T", case["confidence_note"]),
              ("T", "Infrastructure only. No person is named or profiled. Weak clues (e.g. shared hosting) were not used.")]
    pages, cur, y = [], [], 800
    for kind, txt in lines:
        size = 15 if kind == "H" else 12 if kind == "H2" else 9
        font = "F2" if kind in ("H", "H2") else "F1"
        if y < 50:
            pages.append(cur); cur, y = [], 800
        y -= size + 3
        txt = "".join(ch if 32 <= ord(ch) < 127 else "?" for ch in txt)
        cur.append("BT /%s %d Tf 40 %d Td (%s) Tj ET" % (font, size, y, _esc(txt)))
    pages.append(cur)
    objs = []
    def add(b):
        objs.append(b); return len(objs)
    add("<< /Type /Catalog /Pages 2 0 R >>")
    add(None)  # pages placeholder
    f1 = add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    f2 = add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>")
    kids = []
    for pg in pages:
        stream = "\n".join(pg)
        c = add("<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream))
        p = add("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents %d 0 R /Resources << /Font << /F1 %d 0 R /F2 %d 0 R >> >> >>" % (c, f1, f2))
        kids.append("%d 0 R" % p)
    objs[1] = "<< /Type /Pages /Kids [%s] /Count %d >>" % (" ".join(kids), len(kids))
    out, offs = "%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offs.append(len(out.encode("latin-1")))
        out += "%d 0 obj\n%s\nendobj\n" % (i, o)
    xref = len(out.encode("latin-1"))
    out += "xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    for o in offs:
        out += "%010d 00000 n \n" % o
    out += "trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref)
    with open(path, "wb") as f:
        f.write(out.encode("latin-1"))
