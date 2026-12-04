"""Add new data without rebuilding the world.

Users add domain records (JSON or CSV, same columns as world/indicators.json). Rows are validated,
saved to out/user_domains.json and merged in memory by World(extra=...). The original world files
are never changed, and removing the added data restores the original world.
"""
import csv
import io
import json
import os
import re
from datetime import date

from .graph import ROOT

OUT = os.path.join(ROOT, "out")
FIELDS_OUT = ["domain", "ip", "registrar", "nameserver", "registered", "kit_hash", "cert_fp", "tracker_id", "upi",
              "phone", "telegram", "status"]
EXTRA = os.path.join(OUT, "user_domains.json")
MAX_BYTES = 5 * 1024 * 1024


def parse_upload(text):
    """JSON ({"domains": [...]} or a list) or CSV with the same columns as world/indicators.json.
    Returns (rows, errors). Nothing is trusted: every row is validated."""
    text = text.lstrip("\ufeff")
    rows = []
    t = text.strip()
    if t.startswith("{") or t.startswith("["):
        obj = json.loads(t)
        rows = obj.get("domains", []) if isinstance(obj, dict) else obj
    else:
        rows = list(csv.DictReader(io.StringIO(text)))
    if not isinstance(rows, list):
        raise ValueError("expected a list of domain records")
    good, errs = [], []
    for i, r in enumerate(rows, 1):
        if not isinstance(r, dict):
            errs.append("row %d: not a record" % i)
            continue
        d = str(r.get("domain") or "").strip().lower()
        if not re.match(r"^[a-z0-9]([a-z0-9.-]{0,251})[a-z0-9]$", d) or "." not in d:
            errs.append("row %d: bad or missing domain" % i)
            continue
        reg = str(r.get("registered") or "").strip()
        try:
            date.fromisoformat(reg)
        except ValueError:
            errs.append("row %d (%s): registered must be YYYY-MM-DD" % (i, d))
            continue
        rec = {k: (str(r.get(k)).strip() or None) if r.get(k) not in (None, "") else None for k in FIELDS_OUT}
        rec["domain"], rec["registered"] = d, reg
        rec["status"] = (rec["status"] or "live").lower()
        if rec["status"] not in ("live", "parked", "down", "taken_down", "suspended"):
            rec["status"] = "live"
        good.append(rec)
    return good, errs




def load_extra():
    if os.path.isfile(EXTRA):
        try:
            with open(EXTRA) as f:
                return json.load(f)
        except ValueError:
            return []
    return []


def merge_and_save(existing, rows):
    """Rows with the same domain replace the older row."""
    by = {d["domain"]: d for d in existing}
    for r in rows:
        by[r["domain"]] = r
    out = list(by.values())
    os.makedirs(os.path.dirname(EXTRA), exist_ok=True)
    with open(EXTRA, "w") as f:
        json.dump(out, f, indent=1)
    return out


def clear_extra():
    if os.path.isfile(EXTRA):
        os.remove(EXTRA)
