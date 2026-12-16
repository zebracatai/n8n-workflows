# Create faceless YouTube Shorts from a prompt with Zebracat

Type a topic into a form. Zebracat plans a vertical, narrated Short (a voice over footage, nobody on camera), you
approve its exact price, and the form plays the finished video. It is saved as a draft. With publishing turned on, a
last page shows the YouTube channel, privacy, time and time zone, and the Short is posted only if you choose to.

For creators and small teams who want Shorts without filming, and who want to see the price and the video before
anything is spent or posted.

## What you need

- n8n (self-hosted or n8n Cloud) with Forms and Data Tables. The import was checked on n8n 3.5.8, and every page of
  the form was run on 3.5.8 against a test copy of the API (see [Checks](#checks)).
- A Zebracat API key from https://studio.zebracat.ai/developers, with API balance on it. API keys pay from the API
  dollar balance, separate from plan credits.
- For posting only: a YouTube channel connected to your Zebracat account. n8n needs no YouTube credential; Zebracat
  posts for you.

## Set it up

1. In n8n: **Workflows → Import from File**, pick [workflow.json](workflow.json).
2. Create the Zebracat credential: **Header Auth**, Name `X-API-KEY`, Value your API key. All Zebracat nodes (List
   voices, List visual styles, Plan the video, Check the video, Read the plan, Get the price, Generate the video, Find
   your YouTube channel, Post to YouTube) use it. It is only sent to `api.zebracat.ai`.
3. On the **Describe your Short** form, create a **Basic Auth** credential with a username and password you choose.
   The form asks for them, so only people you give them to can request Shorts. The workflow cannot be published
   without it.
4. Open the **Settings** node and fill in:

   | Setting | What to put |
   |---|---|
   | `maxUsd` | the most one Short may cost in US dollars. `0` (the default) plans and prices only and never generates |
   | `allowPublishing` | `false` (the default): Shorts stay drafts. `true`: after the preview, a page offers to post it |
   | `youtubePrivacy` | `private` (the default), `unlisted` or `public`. Post a private test first |
   | `publishAt` | empty: post right away. Or a date and time such as `2026-12-20T09:00`, read in the workflow's time zone and at least two minutes ahead |
   | `jobTable` | the Data Table name (`zebracat_shorts`). The workflow makes it on the first run |
   | `pollSeconds`, `maxPolls` | how often to check a running video (30 s) and how many checks before the form stops waiting (40, so 20 minutes) |

5. To see the right time zone on the post page, set it in the workflow's **Settings → Timezone**.

You do not need to edit any code or build any request.

## What the form does

1. **Describe your Short**: the topic, the language, the length (15, 30, 45 or 60 seconds) and the footage (let
   Zebracat choose, AI video, AI images or stock).
2. **Voice and style**: up to 50 of Zebracat's voices for that language and its visual styles, read from your
   account, or "Let Zebracat choose".
3. Zebracat makes a plan (free). The video is always vertical (9:16) and narrated.
4. **Approve the price**: the exact price with a link to the plan in Zebracat. Nothing is spent unless you choose
   *Generate it*. This page appears only when the price is known, your balance covers it and it is at or under
   `maxUsd`; otherwise the form ends with the price and the reason.
5. The form waits while the Short is made (generating takes a few minutes per minute of video).
6. **Your Short is ready**: the video plays on the page, with links to the file and to the Zebracat editor. It is a
   draft in your Zebracat projects.
7. With `allowPublishing` on, **Publish your Short?** shows the video, the channel, the privacy, the time and the time
   zone, with a title and caption you can edit. *Keep it as a draft* posts nothing.

The form works while you test it (*Execute workflow*). Its public address works only after you publish the workflow,
and it asks for the Basic Auth username and password. Anyone who has them can request Shorts within `maxUsd`, so
share them only with people who may spend from your API balance.

## What it costs

Planning, reading the plan, the price and the voice and style lists are free. Generating spends from your API
balance: the price is the plan's quote (`GET /videos/{task_id}/quote`), and Generate charges that amount. If a
video fails, the money held for it is released. Prices are in the API reference:
https://api.zebracat.ai/docs/guides/costs.md

With `maxUsd` at 0 nothing is ever spent: the form ends with the price, so you can see what a Short would cost first.

## Statuses you will see

Each request is a row in the Data Table, found by `request_id` (the n8n execution ID).

| Status | Meaning |
|---|---|
| `planning` | the plan is being made |
| `needs_review` | not generated: over `maxUsd`, balance too low, the price unknown, or the plan asks a question. `message` says which |
| `declined` | you chose *Do not generate*; nothing was spent |
| `generating` | you approved the price (`usd`, `approved_at`) and the Short is being made |
| `pending` | still being made when the form stopped waiting; it will be in your Zebracat projects |
| `draft` | finished and not posted: `video_url`, `editor_url`. Also the status when you kept it as a draft or posting was not possible |
| `post_sent` | sent to YouTube: `scheduling_id`, and `post_id` and `post_url` when YouTube has answered |
| `scheduled` | will be posted at `publishAt` |
| `post_failed` | YouTube refused it; `message` has the reason and the Short stays a draft |
| `invalid`, `error` | the request or a call was rejected; `message` has the reason from Zebracat |

## Paying and posting once

- The plan request carries an Idempotency-Key made from the execution ID, and Generate a key made from the Job ID
  and the plan revision, so a repeated request is not charged twice.
- Posting has no Idempotency-Key in the API, so the workflow reads the request's row before posting and posts only
  if no scheduling ID is saved there.
- A post goes only to the channel shown on the page, with the privacy shown on the page.

## Problems

| You see | Why | Fix |
|---|---|---|
| Something went wrong: 401 Invalid API key | the Header Auth value is wrong or the name is not `X-API-KEY` | paste the key again from https://studio.zebracat.ai/developers |
| Not generated: balance does not cover | your API balance is lower than the price | top up on the Developers page, then fill in the form again |
| Not generated: over your limit | the price is above `maxUsd` | raise `maxUsd` or pick a shorter length |
| Only "Let Zebracat choose" in the voice list | no voices for that language name, or the list did not load | check the language's spelling, or keep Zebracat's choice |
| No YouTube channel is connected | YouTube is not connected to your Zebracat account | connect it in Zebracat, then publish the draft from the editor |
| Still being made | the Short took longer than `maxPolls` checks | open it from your Zebracat projects later |

## Change it

- Other aspect ratios or a brand kit go in the body built by *Check the request*. Every field is in the API
  reference: https://api.zebracat.ai/docs
- Unattended mode (a schedule that makes and posts Shorts without the form) is not included: it should come only
  after you have approved accounts, a budget and a schedule.

## Checks

`python tests/n8n_e2e.py prompt-to-youtube-short` (needs Docker) imports this workflow into a fresh n8n 3.5.8 and
fills in every page of the form against the test API in `tests/stub_api.py` (with the form's Basic Auth turned off
in that test copy). It checks that a declined price
generates nothing, that a declined post leaves the draft, that an approved post is private and sent once with the
title and caption from the page, and that without a connected channel nothing is posted.
