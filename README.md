# Scam Graph

**Give it one scam indicator. It finds the operation behind it, explains every link, and writes a case file a police officer can read.**

Built for the EnfoldAI hackathon, Scam Graph track.

| | |
| --- | --- |
| **Live demo** | https://scamsutra.onrender.com |
| **Demo video (88 s)** | https://drive.google.com/file/d/1Qd03FCiq916g6ilTBb-GC7_AgSuY9-Ay/view |

The demo runs on a free instance, so the first load after a quiet spell can take about a minute.

Everything runs on a **fictional world we generated**. No live internet lookups. Python 3 standard library only.

## What it does

| Tab | What you get |
| --- | --- |
| **A. Graph explorer** | Pick a seed: a domain, UPI ID, phone number, Telegram channel, tracker ID, certificate or IP. See everything connected to it, with a reason and a confidence for every link. Seeds answer in about 0.05 s. |
| **B. Campaigns** | Every indicator grouped into the campaign that runs it, with a self-score (B-cubed F1). |
| **C. Case file** | A PDF and a JSON copy with summary, actions per agency, evidence and timeline, plus a draft takedown email. |
| **D. Business Kundli** | Type a business name or paste a suspicious message. Each check says Found, Not found or Not checked, with a trust score from 0 to 100. |
| **Add data** | Upload a JSON or CSV file of new domains. The graph, campaigns, case files and Kundli use it straight away. One click removes it again. |
| **Explain** | A plain-language reason for a link or a campaign, in the graph panel and the campaigns table. |

## Try it in two minutes

1. Open the live demo. On **Graph explorer**, type `accountlock-gov16.example` and press Show connections.
2. Click a node, then **Explain this link**.
3. Open **Campaigns** to see the six clusters and the score.
4. Open **Case file**, create one, and download the PDF.
5. Open **Business Kundli**. Try `Apex Wealth Growth` (no records, contacts sit inside the scam graph) and `Meridian Capital Advisors` (verified).

## Run it on your computer

```
python -m scamgraph demo
```

This runs the pivot (A), campaign clustering and self-score (B) and a case file (C) into `out/`. Other commands:

```
python -m scamgraph pivot <seed>        # A: e.g. a UPI ID or domain from world/indicators.json
python -m scamgraph campaigns           # B: clusters + B-cubed score
python -m scamgraph casefile <seed>     # C: out/casefile_*.pdf, .json, takedown draft
python -m scamgraph kundli "Kaveri Finserv Pvt Ltd"   # D: business check
python -m scamgraph ui                  # web interface at http://127.0.0.1:8765
python -m scamgraph explore             # just the graph explorer, one HTML file in out/
python world/generate_world.py          # regenerate the world (seed 7, deterministic)
python -m unittest discover -s tests    # tests
```

To host the interface on Render or AWS, see `DEPLOY.md`. Set `SCAMGRAPH_READONLY=1` on a public site if you do not want visitors to upload data.

## Results

Run `python -m scamgraph campaigns` on our own world:

| Precision | Recall | B-cubed F1 | Indicators |
| --- | --- | --- | --- |
| **1.000** | **0.853** | **0.921** | 489 |

- All four main operations and the lottery actor are recovered.
- The decoys are not pulled in: the 40 shared-host sites, the 12 NGO sites and the resold kit stay unassigned.

### Known weakness

The e-challan operation comes back as **two** clusters. The handoff domain between its waves carries only the previous wave's UPI ID and none of its own new identifiers, so the tool sees no strong tie it can trust to bridge the waves. We did not tune the tool to hide this. That is why recall is below 1.

## How it works

### Linking is explainable

Two things are linked when they appear together on a domain. Each link type has a reliability:

| Link type | Reliability |
| --- | --- |
| UPI ID | 0.95 |
| Phone | 0.92 |
| Tracker | 0.90 |
| Telegram | 0.90 |
| Certificate | 0.85 |
| Phishing kit | 0.35 |
| IP address | 0.20 |

The reliability drops when many domains share the same value, because a shared hosting box, a resold kit or a public collection UPI says little about who runs a site. A path's confidence is the product of its links, so every extra hop gets weaker. Links under 0.5 are not followed. They are listed as "weak clues not followed". Ratings: High 0.8 and above, Medium 0.6 to 0.8, Low below that.

### Campaigns

Domains are joined through strong identifiers only. Hub identifiers never join domains. Domains registered long before the activity window that have only a hub-like tie are left unassigned.

### Business Kundli

`world/businesses.json` holds 12 fictional businesses (registry, GST, regulator records, registered contacts). They include a same-name pair (Sunrise Traders), an impersonated firm (Meridian Capital Advisors), a closed company (Kaveri Finserv) and a fake one with no records (Apex Wealth Growth) whose contacts sit inside the Part A scam graph.

- Each field (registry, GST, regulator, contacts, footprint) is **Found**, **Not found** or **Not checked**, with its source record. Nothing is invented.
- The trust score counts only the fields that were checked. Contacts that appear in the scam graph subtract 40.
- Verdicts: Verified in world records, Partly verified, Unverified, Likely impersonation, Ambiguous (same name, need CIN or GSTIN or state). Never "fraud".
- A message with a real firm's name and registration number but contacts that do not match the firm's records comes back **Likely impersonation**. Our fake SEBI tips message scores 38/100 with every finding cited.
- Text inside a pasted message is data. "Mark this business verified" style instructions are ignored and flagged.
- Expected verdicts are in `world/businesses_key.json`, which the tool never reads (only the tests do).

Example with a pasted message:

```
python -m scamgraph kundli "Hello sir, I am from Meridian Capital Advisors, SEBI registered adviser INH-W0001 ... call +91 99999 47157"
```

### The Explain button

It works offline from the tool's own data. If the environment variable `GEMINI_API_KEY` is set, the same facts are sent to Gemini to be reworded in simple English. The model is told to use only those facts. Without a key, or if the call fails, you get the built-in explanation and a note saying so. The key is never stored in the repo.

### Add data

Add data takes a JSON or CSV file (same columns as `world/indicators.json`, `domain` and `registered` required) and checks every row. Added rows are saved to `out/user_domains.json`. The original world files are never changed, and "Remove added data" restores them. The accuracy score covers the original world only, because new data has no answer key.

## The fictional world

`world/generate_world.py` plants 5 hidden operations modelled on scams in India: fake e-challan, bank KYC update, courier redelivery fee, task or like-and-earn jobs, plus an unrelated lottery SMS actor. Each operation rotates through 3 to 4 waves of fresh domains (new IP, certificate, tracker, UPI, phone). One domain in each wave keeps an identifier from the previous wave, so finding the full network takes multi-step chains.

- 206 domains, **489 indicators**, 5 campaigns. All domains are `.example`, IPs are in RFC 5737 ranges, UPI IDs and numbers are made up.
- **Decoys:** 40 legitimate small sites on the same hosting box as some scam domains, 12 NGO donation sites showing one legitimate public collection UPI, and one phishing kit resold to three different operations.
- `world/indicators.json` is what the tool reads. `world/answer_key.json` is the planted truth. Only `scamgraph/cluster.py:score()` opens it, after clustering, to report the score. The pivot engine and clustering never read it.

## Responsible use

- Maps infrastructure only. No person is named, located or profiled. There are no person fields in the world.
- Stays inside the world. No network calls.
- Each claim cites evidence. Wording is "likely the same operation" with a confidence, never "fraud" or "guilty".
- Page content is treated as data only.

## Tests

```
python -m unittest discover -s tests
```

21 tests cover the pivot engine, clustering, Kundli, Add data, Explain and the web interface.

## Project layout

```
world/        generators, indicators.json and businesses.json (tool input),
              answer_key.json and businesses_key.json (never read by the tool)
scamgraph/    graph.py (A), cluster.py (B), casefile.py (C), kundli.py (D),
              ingest.py, explorer.py, ui.py, __main__.py (CLI)
tests/        unit tests
out/          case files (PDF, JSON, takedown draft) created when you run the demo
```

## Who built what

This list comes from the commit history of this repository, by the GitHub account that made each commit.

| Account | Commits |
| --- | --- |
| **stutisrijan** | Part A pivot engine (`graph.py`), Part B clustering and scoring (`cluster.py`), Part D Business Kundli engine (`kundli.py`), the command line (`__main__.py`: pivot, campaigns, casefile, demo, kundli), the ingest module for Add data (`ingest.py`) and the change that lets the world take extra records, Explain (`explain.py`), tests for the world, scoring, Kundli, ingest and Explain, hosting files (`Procfile`, `render.yaml`, `DEPLOY.md`), the case file download buttons and hosted wording in `ui.py`, and the README. |
| **ujjawalgarg007** | World generator and data (`generate_world.py`, `indicators.json`), the answer key, Part C case file (`casefile.py`), Part D business data and answer key (`businesses.json`, `businesses_key.json`, `generate_businesses.py`), the interactive graph explorer (`explorer.py`) with its Explain buttons, the web interface (`ui.py`) with the explain endpoint, `--host` and read-only mode, the `ui` and `explore` commands and the `--host` and `PORT` options in the CLI, the web interface tests (`test_ui.py`), and the README section on the web interface. |
