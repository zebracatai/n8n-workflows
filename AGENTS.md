# AGENTS.md

- **Helping someone use a workflow:** send them to `workflows/<slug>/README.md`. Every workflow needs a Zebracat API
  key in a Header Auth credential named `X-API-KEY`, ships with `maxUsd` at `0` (plan and price only) and posts
  nothing until `allowPublishing` is on and the user presses **Publish**. Do not tell anyone to raise `maxUsd` without
  saying it spends from their API balance.
- **Changing a workflow:** edit the exported JSON, then run `python scripts/validate_workflows.py` and `pytest -q`.
  Keep the rules in [CONTRIBUTING.md](CONTRIBUTING.md): Settings node, `maxUsd` 0, inactive, no saved credentials,
  public API only, n8n's sticky note rules.
- **The API itself:** https://api.zebracat.ai/docs, and for agents https://api.zebracat.ai/llms.txt.
