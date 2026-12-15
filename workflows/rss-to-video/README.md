# Turn RSS articles into short videos with Zebracat

Point the workflow at a blog or news feed. Each run takes one new article, makes a short video from its link, and
saves the video link in an n8n Data Table, with an optional Slack message. It shows you the exact price before
anything is spent, and each article is made once.

For publishers, newsletters and content teams who want a video version of each new post.

## What you need

- n8n (self-hosted or n8n Cloud) with Data Tables. The import was checked on n8n 3.5.8, and the workflow was run on
  3.5.8 against a test copy of the API (see [Checks](#checks)).
- A Zebracat API key from https://studio.zebracat.ai/developers, with API balance on it. API keys pay from the API
  dollar balance, separate from plan credits.
- An RSS or Atom feed URL.
- Slack, only if you want a message for each finished video.

## Set it up

1. In n8n: **Workflows → Import from File**, pick [workflow.json](workflow.json).
2. Create the Zebracat credential: **Header Auth**, Name `X-API-KEY`, Value your API key. The five Zebracat nodes
   (Plan the video, Check the video, Read the plan, Get the price, Generate the video) use it. It is only sent to
   `api.zebracat.ai`.
3. Open the **Settings** node and fill in:

   | Setting | What to put |
   |---|---|
   | `feedUrl` | your feed's URL |
   | `maxUsd` | the most one video may cost in US dollars. `0` (the default) plans and prices only and never generates |
   | `seconds` | video length, 1 to 600 (30) |
   | `aspect` | `vertical` (9:16), `horizontal` (16:9) or `square` |
   | `language` | the video's language by its English name, such as `english` or `german` |
   | `sampleNewestOnFirstRun` | `true`: the first run plans the newest article as a sample. `false`: the first run only records what is already in the feed |
   | `allowedHosts` | optional, comma-separated, such as `blog.example.com`. Articles linking anywhere else are saved as `error` and not planned |
   | `notifySlack`, `slackChannel` | `true` and a channel to get a Slack message per finished video |
   | `jobTable` | the Data Table name (`zebracat_rss_articles`). The workflow makes it on the first run |
   | `pollSeconds`, `maxPolls` | how often to check a running video (30 s) and how many checks before the run stops and leaves it `pending` (40, so 20 minutes) |

4. For Slack only: enable the **Send a notification** node, give it a Slack credential, and set `notifySlack` to
   `true`.

You do not need to edit any code or build any request.

## What a run does

1. Makes the Data Table if it does not exist, reads the articles saved for this feed and reads the feed.
2. Saves every article it has not seen before. On the very first run they are saved as `skipped`, so old articles
   are never made into videos; with `sampleNewestOnFirstRun` the newest one is `queued` instead. After that, each
   new article is saved as `queued`.
3. Picks one article: a video that is still being made (it carries on with that one), else the oldest `queued` one.
4. Marks it `processing`, asks Zebracat for a plan from the article link (free) and saves the Job ID right away.
5. Waits for the plan, then reads its exact price.
6. Generates only when the dollar price is known, your balance covers it and it is at or under `maxUsd`. Otherwise
   the article becomes `needs_review` with the price and the reason in `error`.
7. Waits for the video (generating takes a few minutes per minute of video) and saves `done` with the video link and
   the Zebracat editor link.
8. With Slack on, posts the video link to your channel.

The hourly schedule trigger ships turned off. Turn it on only after a test run. One article per run keeps each run
short; with the hourly trigger that is up to 24 videos a day, so set `maxUsd` with that in mind.

## What it costs

Planning, reading the plan and the price are free. Generating spends from your API balance: the price is the plan's
quote (`GET /videos/{task_id}/quote`), and Generate charges that amount. If a video fails, the money held for it is
released. Prices are in the API reference: https://api.zebracat.ai/docs/guides/costs.md

With `maxUsd` at 0 nothing is ever spent: each article stops at `needs_review` with its price, so you can see what a
video would cost first.

## Statuses you will see

These are in the `status` column of the Data Table.

| Status | Meaning | What to do |
|---|---|---|
| `skipped` | was in the feed before the first run | nothing. Set it to `queued` to make it after all |
| `queued` | waiting for a run | nothing |
| `processing` | the run is working on it | nothing |
| `pending` | still being made when the run stopped waiting | nothing: the next run checks the same job |
| `done` | finished; `video_url` is the video, `editor_url` opens it in Zebracat | nothing |
| `needs_review` | not generated: over `maxUsd`, balance too low, or the plan asks a question. `error` says which | fix it, then set the status to `queued`. The same Job ID is used, so the plan is not made again |
| `error` | the link or the request was rejected. `error` has the reason from Zebracat | fix the cause and set it to `queued`. To start over with a new plan, also clear `task_id` |

## Paying once

- Every plan request carries an Idempotency-Key made from the feed and the article. Sent again within 24 hours,
  Zebracat answers the same plan instead of making a second one.
- Generate carries a key made from the Job ID and the plan revision, so a repeated Generate is not charged twice.
- An article is known by the feed and its guid (or its link without `utm_` tracking), so the same article seen again
  is not made again.
- A Slack message that fails is retried on the next run, and only the message is sent again.
- Run one copy of the workflow per feed at a time, and keep the schedule longer than one run takes. Data Tables have
  no lock, so two runs at the same moment could pick the same article; the Idempotency-Key then still returns one plan.

## Problems

| You see | Why | Fix |
|---|---|---|
| error: 401 Invalid API key | the Header Auth value is wrong or the name is not `X-API-KEY` | paste the key again from https://studio.zebracat.ai/developers |
| needs_review: balance does not cover | your API balance is lower than the price | top up on the Developers page, then set the article to `queued` |
| needs_review: over your limit | the price is above `maxUsd` | raise `maxUsd` or lower `seconds`, then `queued` |
| needs_review: the dollar price is unknown | the quote came back without a dollar amount | contact support@zebracat.ai with the Job ID |
| error: not in allowedHosts | the article links to a site you did not list | add the host to `allowedHosts`, then `queued` |
| The first run made no video | the first run records the feed; `sampleNewestOnFirstRun` was off or `maxUsd` is 0 | set an article to `queued` and raise `maxUsd` |
| Nothing happens | no new article in the feed | wait for a new post, or set a `skipped` article to `queued` |

## Change it

- More choices (a voice, a visual style, a brand kit, the video type) go in the body of Plan the video. Every field
  is in the API reference: https://api.zebracat.ai/docs
- To post the finished video somewhere, add nodes after Write the result. Publishing is left out on purpose: a
  person should look at a video before it goes out.

## Checks

`python tests/n8n_e2e.py rss-to-video` (needs Docker) imports this workflow into a fresh n8n 3.5.8 and runs it
against the test API in `tests/stub_api.py`. It checks the feed rules above: with `maxUsd` 0 nothing is generated;
with a budget, two runs on the same feed make one video, and one new article makes exactly one more.

This workflow uses the current video API (`POST /videos`). The no-code guide's older examples call `/v1/video/blog`
and `/v1/video/status`. Those are legacy routes: they still answer, and new workflows should use `POST /videos`
instead ([migration guide](https://api.zebracat.ai/docs/guides/migrating-to-v2.md)).
