# Zebracat n8n workflows

Importable n8n workflows that make AI videos with [Zebracat](https://www.zebracat.ai): from a spreadsheet row, a new
blog post or a one-line idea. Each one plans the video for free, shows its exact price, and spends only up to the
limit you set. They ship inactive, with spending at $0 and posting off.

| Workflow | Input | Result | Apps |
|---|---|---|---|
| [Google Sheets to Google Drive](workflows/google-sheets-to-drive) | a spreadsheet row with a topic | an MP4 in your Drive folder, its link written back to the row | Google Sheets, Google Drive |
| [RSS articles to short videos](workflows/rss-to-video) | each new article in a feed | a video link per article, kept in an n8n Data Table | RSS, Slack (optional) |
| [Faceless YouTube Shorts from a prompt](workflows/prompt-to-youtube-short) | a topic typed into a form | a vertical Short you preview, then post to YouTube only if you choose | n8n Forms, YouTube through Zebracat (optional) |

No code to edit and no request to build: import the file, bind your credentials, fill in the **Settings** node.

## Start in five minutes

1. Make an API key at https://studio.zebracat.ai/developers. API keys pay from your API dollar balance.
2. In n8n: **Workflows → Import from File**, and pick a workflow's `workflow.json`.
3. Add one **Header Auth** credential: Name `X-API-KEY`, Value your key. Bind it to the Zebracat nodes.
4. Open the **Settings** node. Leave `maxUsd` at `0` for the first run.
5. Press **Execute workflow**. You get the plan and its exact price, and nothing is spent.

To make videos, set `maxUsd` to the most one video may cost in US dollars. More in
[getting started](docs/getting-started.md).

## Sign in

The workflows sign in with an API key only: n8n runs them on a schedule, with nobody there to sign in in a browser.
The key goes in one Header Auth credential and spends your API dollar balance, not your plan's credits. See
[authentication](docs/authentication.md).

## How the workflows keep your money and your channels safe

- **Price first.** Every video is planned (free), then priced from the plan's quote. It is generated only when the
  dollar price is known, your balance covers it, and it is at or under `maxUsd`. An unknown price stops the run.
- **Once per item.** Plan and Generate send an `Idempotency-Key`, and each workflow saves the Job ID before it waits,
  so a retry or a second run picks up the same job instead of paying again.
- **Off until you turn it on.** Schedules ship disabled, the workflows ship inactive, and the Shorts workflow posts
  only after a second approval, as `private` by default.
- **No secrets in the files.** Credentials live in n8n. CI rejects a workflow that carries a key, a saved credential,
  pinned run data or a call to a legacy route.

What each step costs: [billing](docs/billing.md). Statuses and fixes: [troubleshooting](docs/troubleshooting.md).

## Repository layout

```
workflows/<slug>/workflow.json    the file you import
workflows/<slug>/README.md        setup, settings, statuses, costs
workflows/<slug>/metadata.json    name, input, output, apps, tested versions
docs/                             getting started, authentication, billing, troubleshooting, publishing
scripts/validate_workflows.py     the checks CI runs on every workflow
tests/                            validator tests, an API stand-in, and an end-to-end run in n8n (Docker)
```

## Checks

CI runs on every push and pull request, and never calls Zebracat:

- `scripts/validate_workflows.py`: valid JSON, unique node names, working connections, inactive, no pinned data, no
  saved credentials or key-like strings, every Zebracat call to the public API with Header Auth, no legacy routes,
  and n8n's sticky note rules (one overview note with *How it works* and *Setup*, short section notes).
- `pytest`: the validator catches each of those faults, and every shipped workflow spends and posts nothing until
  you change it.
- gitleaks over the whole history.

`tests/n8n_e2e.py` (needs Docker, not in CI) imports a workflow into a throwaway n8n 3.5.8, runs it against
[tests/stub_api.py](tests/stub_api.py), fills in the forms and reads the results:

```sh
python tests/n8n_e2e.py rss-to-video
python tests/n8n_e2e.py prompt-to-youtube-short
```

## More ways to build with Zebracat

- Code examples in Python, JavaScript, cURL and the CLI: [zebracatai/api-examples](https://github.com/zebracatai/api-examples)
- Agent skills and the MCP server for Claude, ChatGPT, Cursor and Codex: [zebracatai/skills](https://github.com/zebracatai/skills)
- API reference: https://api.zebracat.ai/docs

Questions: support@zebracat.ai. Found a security problem: see [SECURITY.md](SECURITY.md).

MIT licensed.
