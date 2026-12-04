"""Generate the fictional scam world.

Writes two files that are kept apart on purpose:
  world/indicators.json  what the investigator tool is allowed to read
  world/answer_key.json  the planted truth, never read by scamgraph/

Everything is made up: .example domains, documentation IP ranges
(192.0.2.x, 198.51.100.x, 203.0.113.x), numbers and UPI IDs that belong to no one.
Run:  python world/generate_world.py   (deterministic, seed 7)
"""
import hashlib
import json
import os
import random
from datetime import date, timedelta

rnd = random.Random(7)
HERE = os.path.dirname(os.path.abspath(__file__))

CAMPAIGNS = [
    # id, theme, domain words, brand-like words, UPI handle stem, waves
    ("camp-challan", "fake e-challan", ["echallan", "trafficfine", "parivahan-pay", "challan-clear"], 4),
    ("camp-kyc", "bank KYC update", ["kyc-update", "bankverify", "kyc-secure", "accountlock"], 4),
    ("camp-courier", "courier redelivery fee", ["parcel-hold", "courier-fee", "redeliver", "dispatch-fix"], 3),
    ("camp-task", "task job / like-and-earn", ["taskearn", "likeandpay", "jobtask", "dailyearn"], 4),
]
TLDS = ["example"]
REGISTRARS = ["NameHarbor", "DomainKart", "RegiStar", "BudgetNames", "QuickReg"]
NS = ["ns1.dnsfarm.example", "ns1.fastdns.example", "ns1.cloudzone.example"]
POOLS = ["192.0.2.", "198.51.100.", "203.0.113."]
START = date(2026, 9, 1)

domains = []  # dicts, no labels
key_assign = {}  # indicator -> label
used = set()


def h(*parts):
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:16]


def uniq_ip(pool_idx=None):
    while True:
        p = POOLS[pool_idx if pool_idx is not None else rnd.randrange(3)]
        ip = p + str(rnd.randint(2, 250))
        if ip not in used:
            used.add(ip)
            return ip


def digits(n):
    return "".join(rnd.choice("0123456789") for _ in range(n))


# a shared-hosting box used by many unrelated sites (weak-clue decoy)
SHARED_HOST = "198.51.100.77"
# a phishing kit sold to two campaigns (kit-sharing decoy)
SHARED_KIT = "kit-" + h("resold-kit")

phones_pool = set()


def phone():
    while True:
        p = "+91 99999 " + digits(5)  # 99999 xxxxx fictional block
        if p not in phones_pool:
            phones_pool.add(p)
            return p


for ci, (cid, theme, words, waves) in enumerate(CAMPAIGNS):
    kit = SHARED_KIT if cid in ("camp-kyc", "camp-task") else "kit-" + h(cid, "kit")
    prev = None
    d0 = START + timedelta(days=ci * 3)
    for w in range(waves):
        # each wave rotates domain, IP, cert, tracker, UPI; handoff keeps one link
        wave_date = d0 + timedelta(days=w * 6)
        cert = "cert-" + h(cid, "cert", str(w))
        tracker = "G-" + h(cid, "ga", str(w)).upper()[:8]
        upi = "%s%s@fakebank" % (words[0].replace("-", "")[:6], digits(4))
        tg = "t.me/%s_%s" % (words[1].replace("-", ""), digits(3))
        ph = phone()
        ip = uniq_ip()
        n_dom = rnd.randint(8, 12)
        wave_domains = []
        for k in range(n_dom):
            dom = "%s-%s%d.example" % (rnd.choice(words), rnd.choice(["in", "gov", "pay", "help", "now"]), rnd.randint(10, 999))
            if dom in used:
                continue
            used.add(dom)
            rec = {
                "domain": dom,
                "ip": ip if rnd.random() < 0.8 else (SHARED_HOST if rnd.random() < 0.3 else uniq_ip()),
                "registrar": rnd.choice(REGISTRARS),
                "nameserver": rnd.choice(NS),
                "registered": (wave_date + timedelta(days=rnd.randint(0, 2))).isoformat(),
                "kit_hash": kit if rnd.random() < 0.9 else "kit-" + h(dom),
                "cert_fp": cert if rnd.random() < 0.7 else "cert-" + h(dom, "c"),
                "tracker_id": tracker if rnd.random() < 0.6 else None,
                "upi": upi if rnd.random() < 0.55 else None,
                "phone": ph if rnd.random() < 0.35 else None,
                "telegram": tg if rnd.random() < 0.3 else None,
                "status": "live" if w == waves - 1 else rnd.choice(["taken_down", "parked", "live"]),
            }
            # guarantee each wave has at least one domain tying all of its identifiers
            wave_domains.append(rec)
        anchor = wave_domains[0]
        anchor.update(upi=upi, phone=ph, tracker_id=tracker, cert_fp=cert, telegram=tg)
        if prev is not None:
            # handoff: one domain of this wave still carries one identifier from the previous wave
            kind = rnd.choice(["upi", "tracker_id", "phone"])
            wave_domains[1][kind] = prev[kind]
            wave_domains[1]["handoff"] = None  # placeholder removed below
            del wave_domains[1]["handoff"]
        prev = {"upi": upi, "tracker_id": tracker, "phone": ph}
        for r in wave_domains:
            domains.append(r)
            key_assign[r["domain"]] = cid

# decoys 1: legitimate sites on the shared hosting box and similar registrars
for i in range(40):
    dom = "%s-store%d.example" % (rnd.choice(["bakery", "tailor", "tutor", "pharmacy", "garage", "florist"]), i)
    domains.append({
        "domain": dom, "ip": SHARED_HOST, "registrar": rnd.choice(REGISTRARS), "nameserver": rnd.choice(NS),
        "registered": (START - timedelta(days=rnd.randint(200, 2000))).isoformat(),
        "kit_hash": None, "cert_fp": "cert-" + h(dom), "tracker_id": None, "upi": None, "phone": None,
        "telegram": None, "status": "live",
    })
    key_assign[dom] = "decoy-shared-host"

# decoys 2: a legitimate payment aggregator whose UPI collect handle is shown on many sites
AGG_UPI = "collect9000@fakebank"
for i in range(12):
    dom = "donate-ngo%d.example" % i
    domains.append({
        "domain": dom, "ip": uniq_ip(), "registrar": "NameHarbor", "nameserver": NS[0],
        "registered": (START - timedelta(days=rnd.randint(300, 900))).isoformat(),
        "kit_hash": None, "cert_fp": "cert-" + h(dom), "tracker_id": None, "upi": AGG_UPI,
        "phone": None, "telegram": None, "status": "live",
    })
    key_assign[dom] = "decoy-aggregator"

# decoys 3: a second, unrelated actor re-using a public template kit that lives on the same /24
for i in range(10):
    dom = "lottery-win%d.example" % i
    domains.append({
        "domain": dom, "ip": uniq_ip(1), "registrar": "BudgetNames", "nameserver": NS[1],
        "registered": (START + timedelta(days=rnd.randint(0, 40))).isoformat(),
        "kit_hash": SHARED_KIT, "cert_fp": "cert-" + h("lot", dom), "tracker_id": "G-" + h("lot", "ga").upper()[:8],
        "upi": "lottery%s@fakebank" % digits(3), "phone": "+91 99998 " + digits(5), "telegram": None, "status": "live",
    })
    key_assign[dom] = "camp-lottery"

rnd.shuffle(domains)

# count indicators
inds = set()
for d in domains:
    for k in ("domain", "ip", "registrar_skip", "kit_hash", "cert_fp", "tracker_id", "upi", "phone", "telegram"):
        v = d.get(k)
        if v:
            inds.add((k, v))

world = {
    "note": "Fictional data only. .example domains, RFC 5737 IPs, made-up UPI IDs and numbers.",
    "domains": domains,
}
os.makedirs(HERE, exist_ok=True)
with open(os.path.join(HERE, "indicators.json"), "w") as f:
    json.dump(world, f, indent=1)

# answer key: labels for every indicator type that can be grouped
ik = {}
for d in domains:
    lab = key_assign[d["domain"]]
    for k in ("domain", "ip", "kit_hash", "cert_fp", "tracker_id", "upi", "phone", "telegram"):
        v = d.get(k)
        if v:
            ik.setdefault("%s:%s" % (k, v), set()).add(lab)
# indicator labels: majority label; shared decoy indicators get the decoy label
final = {}
for i, labs in ik.items():
    if i.startswith("upi:") and i.split(":", 1)[1] == AGG_UPI:
        final[i] = "decoy-aggregator"
    elif i.startswith("kit_hash:") and i.split(":", 1)[1] == SHARED_KIT:
        final[i] = "shared-kit-decoy"
    else:
        final[i] = sorted(labs)[0]
final["ip:" + SHARED_HOST] = "decoy-shared-host"
key = {
    "campaigns": {c[0]: c[1] for c in CAMPAIGNS} | {"camp-lottery": "lottery SMS (unrelated actor)"},
    "decoys": {
        "decoy-shared-host": "legitimate small sites on the same hosting box as some scam domains",
        "decoy-aggregator": "legitimate collection UPI shown on NGO sites",
        "shared-kit-decoy": "one phishing kit resold to campaigns camp-kyc, camp-task and camp-lottery",
    },
    "indicator_labels": final,
}
with open(os.path.join(HERE, "answer_key.json"), "w") as f:
    json.dump(key, f, indent=1, sort_keys=True)
print("domains:", len(domains), "indicators:", len(final))
