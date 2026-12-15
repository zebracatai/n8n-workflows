# Generate AI videos from Google Sheets and save them to Google Drive with Zebracat

Write a topic in a spreadsheet row, run the workflow, and the finished MP4 lands in your Google Drive folder with its
link written back to the row. Each run makes at most one video, and it shows you the exact price before anything is
spent.

For marketers, agencies and creators who plan videos in a spreadsheet and want the files in Drive without opening
another app.

## What you need

- n8n (self-hosted or n8n Cloud). The import was checked on n8n 3.5.8.
- A Zebracat API key from https://studio.zebracat.ai/developers, with API balance on it. API keys pay from the API
  dollar balance, separate from plan credits.
- A Google account for Sheets and Drive.

## Set it up

1. Make a sheet with this first row (or import [example-input.csv](example-input.csv)):

   | ID | Topic | Language | DurationSeconds | Status | VideoURL | Job ID | Error | Updated At |
   |---|---|---|---|---|---|---|---|---|
   | 001 | Three morning habits | English | 30 | Ready | | | | |
   | 002 | Five marketing mistakes | German | 45 | Ready | | | | |
   | 003 | How solar panels work | English | 60 | Draft | | | | |

2. In n8n: **Workflows → Import from File**, pick [workflow.json](workflow.json).
3. Create the credentials when n8n asks, or open each node:
   - Zebracat: **Header Auth**, Name `X-API-KEY`, Value your API key. The five Zebracat nodes (Plan the video,
     Check the video, Read the plan, Get the price, Generate the video) use it. It is only sent to
     `api.zebracat.ai`.
   - Google Sheets OAuth2 for Read the sheet, Claim the row, Save the job ID and Write the result.
   - Google Drive OAuth2 for Find the file in Drive and Save to Drive.
4. Open the **Settings** node and fill in:

   | Setting | What to put |
   |---|---|
   | `spreadsheetId` | the long ID in your sheet's URL, between `/d/` and `/edit` |
   | `sheetName` | the tab name, for example `Sheet1` |
   | `driveFolderId` | the ID at the end of your Drive folder's URL, after `/folders/` |
   | `maxUsd` | the most one video may cost in US dollars. `0` (the default) plans and prices only and never generates |
   | `aspect` | `vertical` (9:16), `horizontal` (16:9) or `square` |
   | `pollSeconds`, `maxPolls` | how often to check a running video (30 s) and how many checks before the run stops and leaves it `Pending` (40, so 20 minutes) |

You do not need to edit any code or build any request.

## What a run does

1. Reads the sheet and picks one row: a row with a Job ID that is not finished (it carries on with that video), or
   else the first `Ready` row. `Draft`, `Done`, `Error` and `Needs review` rows are left alone.
2. Checks the row: an ID used once, a topic, a language and a length from 1 to 600 seconds.
3. Marks the row `Processing`, asks Zebracat for a plan (free) and saves the Job ID to the row right away.
4. Waits for the plan, then reads its exact price.
5. Generates only when the dollar price is known, your balance covers it and it is at or under `maxUsd`. Otherwise
   the row becomes `Needs review` with the price and the reason in Error.
6. Waits for the video (generating takes a few minutes per minute of video), downloads it and saves it to your folder as
   `<ID>-<Job ID>.mp4`. The file keeps Drive's default private sharing.
7. Writes `Done`, the Drive link and the time to the row, found by its ID, so sorting the sheet is fine.

The schedule trigger (every hour) ships turned off. Turn it on only after a test run.

## What it costs

Planning, reading the plan and the price are free. Generating spends from your API balance: the price is the plan's
quote (`GET /videos/{task_id}/quote`), and Generate charges that amount. If a video fails, the money held for it is
released. Prices are in the API reference: https://api.zebracat.ai/docs/guides/costs.md

With `maxUsd` at 0 nothing is ever spent: each row stops at `Needs review` with its price, so you can see what a
video would cost first.

## Statuses you will see

| Status | Meaning | What to do |
|---|---|---|
| `Processing` | the run is working on it | nothing |
| `Pending` | still being made when the run stopped waiting | nothing: the next run checks the same job |
| `Done` | the video is in Drive; VideoURL is its link | nothing |
| `Needs review` | not generated: over `maxUsd`, balance too low, or the plan asks a question. Error says which | fix it, then set Status back to `Ready`. The same Job ID is used, so the plan is not made again |
| `Error` | the row or the request was rejected. Error has the reason from Zebracat (for example an unsupported language, with the supported ones) | fix the row and set it to `Ready`. To start over with a new plan, also clear Job ID |

## Paying once

- Every plan request carries an Idempotency-Key made from the sheet, the row ID and its inputs. Sent again within 24
  hours, Zebracat answers the same plan instead of making a second one.
- Generate carries a key made from the Job ID and the plan revision, so a repeated Generate is not charged twice.
- A finished video that is already in the folder is not uploaded again, so a run that failed while writing to the
  sheet can be run again safely.
- Run one copy of the workflow per sheet at a time. A sheet cell cannot lock a row against two runs at the same
  moment, so keep the schedule longer than one run takes.

## Problems

| You see | Why | Fix |
|---|---|---|
| Error: 401 Invalid API key | the Header Auth value is wrong or the name is not `X-API-KEY` | paste the key again from https://studio.zebracat.ai/developers |
| Needs review: balance does not cover | your API balance is lower than the price | top up on the Developers page, then set the row to `Ready` |
| Needs review: over your limit | the price is above `maxUsd` | raise `maxUsd` or shorten DurationSeconds, then `Ready` |
| Needs review: the dollar price is unknown | the quote came back without a dollar amount | contact support@zebracat.ai with the Job ID |
| Pending for a long time | long or busy videos take longer | run again later; it resumes the same job |
| Nothing happens | no row has Status `Ready` | set one row to `Ready` |

## Change it

- Language: use the language's English name, such as English, German, Spanish. `GET /video/languages` lists them.
- Length: DurationSeconds per row, 1 to 600.
- More choices (a voice, a visual style, a brand kit, the video type) go in the body of Plan the video. Every field
  is in the API reference: https://api.zebracat.ai/docs

This workflow uses the current video API (`POST /videos`). The no-code guide's older examples call `/v1/video/idea`,
`/v1/video/blog` and `/v1/video/status`. Those are legacy routes: they still answer, and new workflows should use
`POST /videos` instead ([migration guide](https://api.zebracat.ai/docs/guides/migrating-to-v2.md)).
