# Troubleshooting

Each workflow's README has a table of the statuses it writes and what to do about each. These cover all three.

| You see | Why | Fix |
|---|---|---|
| `401` / Invalid API key | the Header Auth value is wrong, or its name is not `X-API-KEY` | paste the key again from https://studio.zebracat.ai/developers |
| `402` / balance does not cover | your API dollar balance is below the price | top up on the Developers page, then run the item again |
| over your limit | the price is above `maxUsd` | raise `maxUsd`, or ask for a shorter video |
| the dollar price is unknown | the quote came back without a dollar amount | the workflow does not generate; write to support@zebracat.ai with the Job ID |
| `429` | a rate limit, a video cap, or the key's own spend limit | wait the `Retry-After` seconds, then run again |
| `pending` / still being made | the video took longer than `maxPolls` × `pollSeconds` | nothing: the next run checks the same job |
| the plan asks a question | the brief was unclear to Zebracat | open the editor link, answer or change the plan, then run again |
| an unsupported language | the language name is not one Zebracat knows | use the English name, such as `english` or `german`; `GET /video/languages` lists them |

Every error from the API carries a `request_id`. Quote it when you write to support@zebracat.ai.

API reference: https://api.zebracat.ai/docs/guides/errors.md
