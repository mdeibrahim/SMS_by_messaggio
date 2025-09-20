messaggio.com — Django webhook receiver for SMS provider

This project contains a minimal Django app that:

- Persists outbound sends (`SentMessage`) when you call the send endpoint.
- Receives provider callbacks (webhooks) and stores them as `WebhookEvent`.
- Verifies incoming webhooks using HMAC-SHA256 (header: `X-Messaggio-Signature`).

Quick start
-----------

1. Create and activate a virtual environment, then install dependencies

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

2. Create a `.env` in the project root and add at least these values

```dotenv
DJANGO_SECRET_KEY=replace-with-a-secret
WEBHOOK_SECRET=replace-with-your-webhook-secret
# Optional: a comma-separated list of provider IPs that may send unsigned webhooks
# TRUSTED_WEBHOOK_IPS=185.64.4.84,103.157.246.136
```

3. Make and apply migrations

```bash
python manage.py makemigrations
python manage.py migrate
```

4. Run the development server

```bash
python manage.py runserver 0.0.0.0:5000
```

5. (Optional) Expose your local server with ngrok so the provider can reach it

```bash
ngrok http 5000
```

Webhook endpoints
-----------------

- Messages webhook: https://<your-host>/webhooks/messages/
- General webhook: https://<your-host>/webhooks/general/
- Send endpoint (example): https://<your-host>/webhooks/sending/  (POST)

Notes about trailing slashes: Django by default canonicalizes URLs with a trailing slash when using the standard router. The project routes end with a trailing slash (e.g. `/webhooks/messages/`) so set your provider callback URLs accordingly.

Testing signed webhooks
-----------------------

Provider webhooks are verified using HMAC-SHA256 over the raw request body. The hex digest must be provided in the `X-Messaggio-Signature` header.

Example: compute signature in Python and send with curl

```python
import hmac
import hashlib

secret = b"replace-with-your-webhook-secret"
body = b'{"message_id":"abc123","status":70}'
sig = hmac.new(secret, body, hashlib.sha256).hexdigest()
print(sig)
```

Then send with curl (replace <sig> and <ngrok-url>)

```bash
curl -v -X POST \
	-H "Content-Type: application/json" \
	-H "X-Messaggio-Signature: <sig>" \
	-d '{"message_id":"abc123","status":70}' \
	https://<ngrok-url>/webhooks/general/
```

Unsigned webhooks and trusted IPs
--------------------------------

Some provider nodes may send unsigned callbacks. The app will accept unsigned webhooks only if the request comes from an IP listed in `TRUSTED_WEBHOOK_IPS` (set in `.env`). It's safer to insist the provider sign every webhook — if you see unsigned callbacks, confirm the provider IPs and add them to `TRUSTED_WEBHOOK_IPS` only after verification.

What to do after a send
-----------------------

1. Call the send endpoint (example `POST /webhooks/sending/` in this project) — the view will persist `SentMessage` rows with the provider response.
2. When the provider posts status updates to `/webhooks/general/` or `/webhooks/messages/`, the app will create `WebhookEvent` rows and update any matching `SentMessage` by `message_id`.

Admin and inspection
--------------------

Register a Django superuser to inspect records via the admin UI

```bash
python manage.py createsuperuser
```

Then visit `http://localhost:5000/admin/` and browse `Sent messages` and `Webhook events`.

Troubleshooting
---------------

- If webhooks return 403, check that the `X-Messaggio-Signature` header matches the HMAC-SHA256 of the raw body using `WEBHOOK_SECRET`.
- If the provider is sending unsigned callbacks, either add their IPs to `TRUSTED_WEBHOOK_IPS` or ask the provider to sign requests.
- Ensure `.env` is loaded early (it's already loaded from `zari_project.settings`).

Further improvements (suggested)
------------------------------

- Add admin model registrations (if not present) for `SentMessage` and `WebhookEvent`.
- Add unit tests for the signature verification logic.
- Support other signature encodings (base64) if your provider uses them.



For check webhook in terminal:

# compute signature (Linux/Mac)
printf '%s' '{"test":"payload"}' > test.json
python - <<'PY'
import hmac,hashlib
body=open('test.json','rb').read()
print(hmac.new(b'<webhook_secrat>', body, hashlib.sha256).hexdigest())
PY

# then send to the endpoint with the signature
curl -v -X POST 'https://03d105c24e16.ngrok-free.app/webhooks/messages/' \
  -H 'Content-Type: application/json' \
  -H 'X-Messaggio-Signature: <hex-from-above>' \
  --data-binary @test.json
