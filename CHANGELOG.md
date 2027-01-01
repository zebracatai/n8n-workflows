# Changelog

## Unreleased

- README and `docs/authentication.md` say why the workflows take an API key only, and what the key spends.
- Google Sheets to Google Drive: one row per run, resumes a running job, writes the Drive link back by row ID.
- RSS articles to short videos: one new article per run, the first run records the feed instead of making old
  articles, a record per article in an n8n Data Table, an optional Slack message.
- Faceless YouTube Shorts from a prompt: a form with Zebracat's voices and styles, price approval, a playable
  preview, and posting only after a second approval, `private` by default.
- All three ship inactive, with `maxUsd` at 0 and posting off, and follow n8n's sticky note guidelines.
- `scripts/validate_workflows.py` and CI; `tests/n8n_e2e.py` runs the RSS and Shorts workflows in n8n 3.5.8 against
  an API stand-in.
- `tests/n8n_e2e.py` also runs on newer n8n (checked on 3.7.9): it waits until n8n has registered the trigger, two runs
  can go side by side, and a server that does not start is removed.
- RSS articles to short videos: the overview note says what the first run does as shipped (it plans the newest article).
- Moved here from `zebracatai/api-examples` (`n8n/`, commit `b5b4cbd`).
