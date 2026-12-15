# Billing

| Step | Costs |
|---|---|
| Plan a video (`POST /videos` with `auto_generate: false`) | free |
| Read the plan, its status and its quote (`GET /videos/{task_id}/quote`) | free |
| Generate (`POST /videos/{task_id}/generate`) | the quote's `usd`, from your API dollar balance |
| Post to YouTube (`POST /scheduling/posts`) | free |
| Download the finished file | free |

A paid job holds its price when it starts, charges it when the video is made, and releases it in full if the job
fails.

## How the workflows decide to spend

Each workflow reads the plan's quote and generates only when all of these hold:

- the quote has a dollar price (`usd` is set, and is not `0` while credits are above `0`);
- `sufficient` is `true`, so your balance covers it;
- the price is at or under `maxUsd` in the **Settings** node.

Otherwise the item stops with its price and the reason (`Needs review` in the sheet, `needs_review` in a Data Table,
or a page in the Shorts form). With `maxUsd` at `0`, the default, nothing is ever generated.

A schedule multiplies this: the RSS workflow makes at most one video per run, so the hourly trigger means up to 24 a
day. Set `maxUsd`, and the key's daily limit, with that in mind.

API reference: https://api.zebracat.ai/docs/guides/costs.md
