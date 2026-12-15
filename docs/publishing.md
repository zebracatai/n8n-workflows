# Publishing

Only [Faceless YouTube Shorts from a prompt](../workflows/prompt-to-youtube-short) posts, and only when you allow it:

- `allowPublishing` is `false` by default. The finished Short stays a draft in your Zebracat projects.
- With it on, the form shows a last page with the YouTube channel connected in Zebracat, the privacy (`private` by
  default), the time and the time zone, with the title and caption you can edit. It posts only when you press
  **Publish**.
- YouTube is connected in Zebracat, not in n8n. With no channel connected there is no post page.
- Before posting, the workflow reads the request's row and posts only when no scheduling ID is saved there, so a
  repeat does not post twice from one n8n. The API has no idempotency key for posts, so two copies of
  the workflow could still post the same video twice.
- If a post fails, the video stays a draft and the reason is saved with status `post_failed`. Publish it from the
  Zebracat editor, or fill in the form again.

The Sheets and RSS workflows never post.

API reference: https://api.zebracat.ai/docs/guides/publish.md
