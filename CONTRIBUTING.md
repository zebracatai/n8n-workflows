# Contributing

Fixes and new workflows are welcome. A workflow is shared here only when someone can import it, bind their own
credentials and get the result its README promises, with nothing spent or posted until they say so.

## A new workflow

1. Build it in n8n with HTTP Request nodes and a Header Auth credential (`X-API-KEY`) for Zebracat. Call the public
   API (`https://api.zebracat.ai/api/v1/public/…`) and `POST /videos`; legacy routes such as `/v1/video/idea` fail the
   checks.
2. Plan first, read the quote, and generate only when the price is at or under a `maxUsd` setting that ships as `0`.
   Send an `Idempotency-Key` on Plan and Generate, and save the Job ID before waiting.
3. Put every value a user changes in one **Settings** node. Ship it inactive, with schedules disabled and posting off.
4. Follow n8n's [sticky note guidelines](https://docs.n8n.io/contribute/create-templates/sticky-note-guidelines.md):
   one yellow overview note named `Start here` in the top-left corner, 100 to 300 words, with `### How it works`,
   `### Setup` and `### Customization`; white section notes under 50 words; a red note only for the step that can
   spend or post.
5. Export it to `workflows/<slug>/workflow.json` and add `README.md` (what you need, setup, what a run does, what it
   costs, statuses, problems) and `metadata.json` (copy the fields from an existing workflow).
6. Remove pinned data, credential names and IDs, spreadsheet IDs, webhook URLs and anything private. Use made-up
   sample data.

## Before a pull request

```sh
pip install pytest ruff
ruff check . && ruff format --check .
python scripts/validate_workflows.py
pytest -q
```

CI runs the same steps and gitleaks. If you changed how a workflow runs, also run `python tests/n8n_e2e.py <slug>`
(Docker) or explain in the pull request how you tested it, with the n8n version.
