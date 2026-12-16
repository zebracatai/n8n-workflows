# Getting started

You need n8n (self-hosted or n8n Cloud) and a Zebracat API key. The workflows were imported and run on n8n 3.5.8;
the RSS and Shorts workflows also need n8n Data Tables.

## 1. Get a key and some balance

Make an API key at https://studio.zebracat.ai/developers. API keys pay from the account's API dollar balance, which
is separate from plan credits; top it up on the same page. You can also give the key an hourly or daily spend limit
there. See [authentication](authentication.md).

## 2. Import

**Workflows → Import from File**, then pick `workflows/<slug>/workflow.json`. Or open the file on GitHub, copy its
contents and paste them onto an empty canvas.

## 3. Bind credentials

Every workflow uses one **Header Auth** credential for Zebracat: Name `X-API-KEY`, Value your key. The overview note
on the canvas lists which nodes take it and which other apps need a credential.

## 4. First run: price only

Open the **Settings** node (the red note marks it) and leave `maxUsd` at `0`. Press **Execute workflow**. The run plans
one video and saves its exact price, and nothing is spent. Read the price in the place the workflow writes its
results: the sheet row, the Data Table or the form's last page.

## 5. Make videos

Set `maxUsd` to the most one video may cost, in US dollars, and run again. A video is generated only when its price
is at or under that number and your balance covers it. Turn on a schedule only after a test run.
