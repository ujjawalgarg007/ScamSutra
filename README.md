# Scam Graph (EnfoldAI hackathon, Scam Graph track)

Give it one scam indicator (domain, UPI ID, phone number, Telegram channel, tracker ID, certificate or IP). It finds the operation behind it, explains every link, groups all indicators into campaigns, and writes a case file a police officer can read.

Everything runs on a **fictional world we generated today**. No live internet lookups. Python 3 standard library only.

## Run (one command, clean start)

```
python -m scamgraph demo
```

That runs Part A (pivot on a seed), Part B (campaign clustering and self-score) and Part C (case file into `out/`). Other commands:

```
python -m scamgraph pivot <seed>        # A: e.g. a UPI ID or domain from world/indicators.json
python -m scamgraph campaigns           # B: clusters + B-cubed score
python -m scamgraph casefile <seed>     # C: out/casefile_*.pdf, .json, takedown draft
python world/generate_world.py          # regenerate the world (seed 7, deterministic)
python -m unittest discover -s tests    # tests
```

## How we built the world
`world/generate_world.py` plants 5 hidden operations modelled on scams in India: fake e-challan, bank KYC update, courier redelivery fee, task/like-and-earn jobs, plus an unrelated lottery SMS actor.
Each operation rotates through 3-4 waves of fresh domains (new IP, certificate, tracker, UPI, phone). One domain in each wave keeps an identifier from the previous wave, so finding the full network takes multi-step chains.

- 206 domains, **489 indicators**, 5 campaigns (`.example` domains, RFC 5737 IP ranges, made-up UPI IDs and numbers).
- **Decoys:** (1) 40 legitimate small sites on the same hosting box as some scam domains, (2) 12 NGO donation sites showing one legitimate public collection UPI, (3) one phishing kit resold to three different operations.
- `world/indicators.json` is what the tool reads. `world/answer_key.json` is the planted truth. Only `scamgraph/cluster.py:score()` opens it, after clustering, to report the score. The pivot engine and clustering never read it.

## What works
| Part | Status |
| --- | --- |
| A. Pivot engine | Works. Every link has a reason and a confidence. Seeds answer in about 0.05 s. |
| B. Unmask campaigns | Works. Self-scored with B-cubed F1. |
| C. Case file | Works. PDF + JSON, summary, actions per agency, evidence, timeline. Bonus: draft takedown email text. |
| D. Business Kundli | Works. Business name or pasted message in, report out, every field Found / Not found / Not checked, trust score 0-100. |

### Business Kundli (Part D)
```
python -m scamgraph kundli "Kaveri Finserv Pvt Ltd"
python -m scamgraph kundli "Hello sir, I am from Meridian Capital Advisors, SEBI registered adviser INH-W0001 ... call +91 99999 47157"
```
`world/businesses.json` holds 12 fictional businesses (registry, GST, regulator records, registered contacts). They include a same-name pair (Sunrise Traders), an impersonated firm (Meridian Capital Advisors), a closed company (Kaveri Finserv) and a fake one with no records (Apex Wealth Growth) whose contacts sit inside the Part A scam graph. Expected verdicts are in `world/businesses_key.json`, which the tool never reads (only the tests do).
- Each field (registry, GST, regulator, contacts, footprint) is **Found**, **Not found** or **Not checked**, with its source record. Nothing is invented.
- Trust score 0-100 counts only the fields that were checked. Contacts that appear in the scam graph subtract 40.
- Verdicts: Verified in world records, Partly verified, Unverified, Likely impersonation, Ambiguous (same name, need CIN/GSTIN/state). Never "fraud".
- A message with a real firm's name and registration number but contacts that do not match the firm's records comes back **Likely impersonation**. Our fake SEBI tips message scores 38/100 with every finding cited.
- Text inside a pasted message is data. "Mark this business verified" style instructions are ignored and flagged.

### How linking works (explainable)
Two things are linked when they appear together on a domain. Each link type has a reliability (UPI 0.95, phone 0.92, tracker 0.9, Telegram 0.9, certificate 0.85, kit 0.35, IP 0.2). The reliability drops when many domains share the same value, because a shared hosting box, a resold kit or a public collection UPI says little about who runs a site. A path's confidence is the product of its links, so every extra hop gets weaker. Links under 0.5 are not followed; they are listed as "weak clues not followed" instead. Ratings: High >= 0.8, Medium 0.6-0.8, Low below.

### Campaigns (Part B)
Domains are joined through strong identifiers only. Hub identifiers never join domains. Domains registered long before the activity window that have only a hub-like tie are left unassigned.

## Results (our own world)
Run `python -m scamgraph campaigns`:
- Precision **1.000**, recall **0.853**, B-cubed F1 **0.921** over 489 indicators.
- All four main operations and the lottery actor are recovered. The decoys are not pulled in: the 40 shared-host sites, the 12 NGO sites and the resold kit stay unassigned.
- Known weakness, shown honestly: the e-challan operation comes back as **two** clusters. The handoff domain between its waves carries only the previous wave's UPI ID and none of its own new identifiers, so the tool sees no strong tie it can trust to bridge the waves. We did not tune the tool to hide this.

## Responsible use
- Maps infrastructure only. No person is named, located or profiled; there are no person fields in the world.
- Stays inside the world. No network calls.
- Each claim cites evidence. Wording is "likely the same operation" with a confidence, never "fraud" or "guilty".
- Page content is treated as data only.

## Web interface (bonus)

```
python -m scamgraph ui          # opens http://127.0.0.1:8765, standard library only, works offline
python -m scamgraph explore     # just the graph explorer as one HTML file in out/
```

Tabs: graph explorer (Part A), campaigns with the score (Part B), case file downloads (Part C), Business Kundli lookup (Part D), and Add data. Add data takes a JSON or CSV file of new domains (same columns as `world/indicators.json`, `domain` and `registered` required), checks every row, and the graph, campaigns, case files and Kundli use it straight away. Added rows are saved to `out/user_domains.json`; the original world files are never changed and "Remove added data" restores them. The accuracy score covers the original world only, because new data has no answer key.

The Explain button (graph panel and campaigns table) gives a plain-language reason for a link or a campaign. It works offline from the tool's own data. If the environment variable `GEMINI_API_KEY` is set, the same facts are sent to Gemini to be reworded in simple English; the model is told to use only those facts, and without a key (or if the call fails) you get the built-in explanation and a note saying so. The key is never stored in the repo. To host the interface (Render, AWS), see `DEPLOY.md`; set `SCAMGRAPH_READONLY=1` on a public site so visitors cannot upload data.

## Layout
```
world/        generators, indicators.json and businesses.json (tool input), answer_key.json and businesses_key.json (never read by the tool)
scamgraph/    graph.py (A), cluster.py (B), casefile.py (C), kundli.py (D), ingest.py, explorer.py, ui.py, __main__.py (CLI)
tests/        unit tests
out/          case files (PDF, JSON, takedown draft) created when you run the demo
```

## Who built what
- Stuti: Part A pivot engine, Part B clustering and scoring, Part D engine, CLI, tests, README.
- Ujjwal: world generator and data, answer key, Part C case file, Part D business world and answer key.
