# Host it (optional)

The app has no dependencies (Python 3.8+ standard library). It reads `PORT` from the environment and listens on `0.0.0.0` when started with `--host 0.0.0.0`.

Start command, for any host:

    python -m scamgraph ui --host 0.0.0.0 --no-browser

Environment variables:

| Name | What it does |
| --- | --- |
| `PORT` | Port to listen on. Most hosts set it for you. Default 8765. |
| `SCAMGRAPH_READONLY` | Set to `1` on a public site. Turns off "Add data" and "Remove added data", so visitors cannot change anything. |
| `GEMINI_API_KEY` | Optional. Turns on the AI wording of the Explain button. Without it the button shows the built-in offline explanation. Set it in the host's dashboard, never in the repo. |
| `GEMINI_MODEL` | Optional. Model name to use. If it is not found, the tool picks an available Gemini flash model. |

## Render

1. New > Web Service > connect the GitHub repo (or paste its public URL).
2. Runtime: Python. Build command: leave empty (or `echo ok`). Start command: `python -m scamgraph ui --host 0.0.0.0 --no-browser`.
3. Environment: add `SCAMGRAPH_READONLY` = `1`, and `GEMINI_API_KEY` if you want the AI wording.
4. Deploy. Free plan sleeps when idle, so the first load can take about a minute.

`render.yaml` in this repo has the same settings if you use a Blueprint.

## AWS (simple option: Elastic Beanstalk or App Runner, or one EC2 machine)

EC2 (a small instance is enough):

    sudo yum install -y git python3        # or: sudo apt install -y git python3
    git clone https://github.com/ujjawalgarg007/ScamSutra && cd ScamSutra
    SCAMGRAPH_READONLY=1 PORT=80 sudo -E python3 -m scamgraph ui --host 0.0.0.0 --no-browser

Open port 80 in the instance's security group. Add `GEMINI_API_KEY=...` in front of the command for the AI wording.
Elastic Beanstalk (Python platform) can use the `Procfile` in this repo as is, with the same environment variables set in its configuration.
