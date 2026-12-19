# BURHAN Mobile Web Chat (Render)

This is a single-user mobile web front end for the existing BURHAN Agent Brain + Cerebras integration.

## Deployment

1. Create a Render Web Service from this GitHub repository and select the branch containing this change.
2. Build command: `pip install . fastapi uvicorn`
3. Start command: `uvicorn mobile_web.app:app --host 0.0.0.0 --port $PORT`
4. Add environment secrets:
   - `CEREBRAS_API_KEY`: your provider key (enter it only in Render's secret settings).
   - `BURHAN_ACCESS_PASSWORD`: a unique password of at least 12 characters.
   - Optional `CEREBRAS_MODEL`: defaults to `qwen-3.8-27b`.
5. Deploy, open the Render URL, and sign in with the access password.

## Storage model and limitations

- The API key stays server-side and is never sent to browser JavaScript.
- This first version is intentionally single-user. The browser sends its memory snapshot to the server and saves the returned snapshot in that browser's local storage.
- Export memory backups periodically. Clearing browser storage or changing browsers/devices loses the local copy unless you restore a backup.
- Render's free service has an ephemeral filesystem and can sleep; this design does not rely on server disk persistence. Free instances can be interrupted and wake slowly.
- This is a prototype, not a production multi-user service. Do not expose it to other users or store highly sensitive information.
- Retrieval is whatever the configured BURHAN runtime provides; the standard Agent Brain configuration uses lexical retrieval unless an embedding provider is configured.
- No external tools are enabled. This app does not train or modify Cerebras model weights.

## Security

Use HTTPS (Render provides TLS), a unique strong access password, and keep the service private to your own use. Do not put either secret in GitHub, browser storage, or chat messages. The password is sent only in HTTPS requests and held in the current browser tab's session storage.
