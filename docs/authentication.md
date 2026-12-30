# Authentication

The workflows call the Zebracat public API, `https://api.zebracat.ai/api/v1/public`, with an API key in the
`X-API-KEY` header. In n8n that is a **Header Auth** credential (Generic Credential Type → Header Auth):

| Field | Value |
|---|---|
| Name | `X-API-KEY` |
| Value | your key, `sk-…`, from https://studio.zebracat.ai/developers |

It is a key and not your Zebracat account because the workflows run on a schedule, with nobody there to sign in in a
browser.

- The key pays from your API dollar balance. Plan credits are not used.
- Only nodes that call `api.zebracat.ai` carry the credential. Downloading a finished video sends no credential, and
  CI checks this.
- A key never expires on its own. Treat it as a password: keep it in n8n's credentials, never in a node's
  parameters, a Code node or a sticky note.
- Each key can have an hourly and a daily limit in dollars, set on the Developers page. Past a limit, paid calls
  answer `429 spend_limit_exceeded` and reads keep working. A key cannot change its own limits.

Google Sheets, Google Drive and Slack use n8n's own credentials for those apps. YouTube is connected inside Zebracat,
not in n8n.

API reference: https://api.zebracat.ai/docs/guides/auth-and-billing.md
