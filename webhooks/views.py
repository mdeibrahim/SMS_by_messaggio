from django.http import HttpResponse, JsonResponse, HttpResponseForbidden, HttpResponseServerError
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_exempt
from django.conf import settings
import os
import hmac
import hashlib
import logging
import json
import http.client

from .models import SentMessage, WebhookEvent

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

WEBHOOK_SECRET = os.environ.get('WEBHOOK_SECRET')
SIG_HEADER = 'X-Messaggio-Signature'  # change if provider uses a different header

# parse trusted IPs from settings (comma-separated)
_TRUSTED_IPS = set()
try:
    _raw = getattr(settings, 'TRUSTED_WEBHOOK_IPS', '')
    _TRUSTED_IPS = {ip.strip() for ip in _raw.split(',') if ip.strip()}
except Exception:
    _TRUSTED_IPS = set()

if not WEBHOOK_SECRET:
    # We avoid raising at import time in production, but warn during startup
    logger.warning('WEBHOOK_SECRET not set; webhooks will reject signatures if not configured')


def get_client_ip(request):
    xff = request.headers.get('X-Forwarded-For') or request.META.get('HTTP_X_FORWARDED_FOR')
    if xff:
        return xff.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


def verify_signature(secret: str, body: bytes, signature_header: str) -> bool:
    if not signature_header:
        return False
    mac = hmac.new(secret.encode('utf-8'), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(mac, signature_header)


@require_POST
@csrf_exempt
def messages_webhook(request):
    print("messages_webhook called--------------------------------")
    signature = request.headers.get(SIG_HEADER, '')
    body = request.body
    client_ip = get_client_ip(request)
    try:
        # if signature present, verify
        if signature and WEBHOOK_SECRET:
            if not verify_signature(WEBHOOK_SECRET, body, signature):
                logger.warning('Invalid signature from %s: %s', client_ip, signature)
                return HttpResponseForbidden('Invalid signature')
            verified = True
        else:
            # allow unsigned only from trusted IPs
            if client_ip in _TRUSTED_IPS:
                logger.info('Accepting unsigned messages webhook from trusted IP %s', client_ip)
                verified = False
            else:
                logger.warning('Missing signature and client IP %s not trusted', client_ip)
                return HttpResponseForbidden('Missing signature')

        payload = json.loads(body.decode('utf-8')) if body else {}
        logger.info('Received messages webhook (verified=%s): %s', verified, json.dumps(payload))
        # Persist the event for auditing
        source_ip = client_ip
        WebhookEvent.objects.create(
            event_id=payload.get('message_id') or payload.get('event_id'),
            event_type=payload.get('type') or 'message',
            payload=payload,
            source_ip=(source_ip if source_ip else None)
        )
        # If the provider included a message_id and status, update SentMessage
        message_id = payload.get('message_id')
        if message_id:
            status_val = payload.get('status')
            SentMessage.objects.filter(external_id=message_id).update(
                status=(str(status_val) if status_val is not None else None),
                provider_response=payload
            )
        return HttpResponse(status=200)
    except Exception:
        logger.exception('Webhook handling error')
        return HttpResponseServerError()


@require_POST
@csrf_exempt
def general_webhook(request):
    signature = request.headers.get(SIG_HEADER, '')
    body = request.body
    client_ip = get_client_ip(request)
    sig_raw = request.headers.get(SIG_HEADER) or request.headers.get('X-Signature') or request.headers.get('X-Hub-Signature')
    logger.info("Incoming signature header (raw): %r", sig_raw)
    logger.info("Incoming headers: %s", dict(request.headers))
    logger.info("Incoming body (first 400 bytes): %r", request.body[:400])

    # compute expected hex for debug
    if WEBHOOK_SECRET and request.body:
        expected_hex = hmac.new(WEBHOOK_SECRET.encode('utf-8'), request.body, hashlib.sha256).hexdigest()
        logger.info("Expected HMAC hex: %s", expected_hex)
    try:
        # signature present -> verify
        if signature and WEBHOOK_SECRET:
            if not verify_signature(WEBHOOK_SECRET, body, signature):
                logger.warning('Invalid signature from %s: %s', client_ip, signature)
                return HttpResponseForbidden('Invalid signature')
            verified = True
        else:
            if client_ip in _TRUSTED_IPS:
                logger.info('Accepting unsigned general webhook from trusted IP %s', client_ip)
                verified = False
            else:
                logger.warning('Missing signature and client IP %s not trusted', client_ip)
                return HttpResponseForbidden('Missing signature')

        payload = json.loads(body.decode('utf-8')) if body else {}
        logger.info('Received general webhook (verified=%s): %s', verified, json.dumps(payload))
        # Persist the general event
        source_ip = client_ip
        WebhookEvent.objects.create(
            event_id=payload.get('message_id') or payload.get('event_id'),
            event_type=payload.get('type') or 'general',
            payload=payload,
            source_ip=(source_ip if source_ip else None)
        )
        # If the payload references a known SentMessage, update it
        message_id = payload.get('message_id')
        if message_id:
            status_val = payload.get('status')
            SentMessage.objects.filter(external_id=message_id).update(
                status=(str(status_val) if status_val is not None else None),
                provider_response=payload
            )
        return HttpResponse(status=200)
    except Exception:
        logger.exception('General webhook handler error')
        return HttpResponseServerError()


# Simple endpoint that sends a test message to the provider and returns the provider response.
# Keep credentials and secrets out of source; this is for testing/demo only.
@require_POST
@csrf_exempt
def Sent_message(request):
    Payload = {
        "recipients": [{"phone": "393382978033"}],
        "channels": ["sms"],
        "sms": {
            "from": os.environ.get('from', ''),
            "content": [{"type": "text", "text": "Hello! This is a test SMS message."}]
        }
    }

    rdata = Payload
    headers_passed = {
        'Accept': 'application/json',
        'Content-Type': 'application/json',
        'Messaggio-Login': os.environ.get('Messaggio-Login', '')
    }

    connection = None
    try:
        logger.info("Opening connection to msg.messaggio.com")
        connection = http.client.HTTPSConnection('msg.messaggio.com')
        logger.info("Payload being sent: %s", json.dumps(rdata, ensure_ascii=False, indent=2))
        connection.request('POST', '/api/v1/send', body=json.dumps(rdata, ensure_ascii=False), headers=headers_passed)
        logger.info("Executing request.")
        response = connection.getresponse()
        body_bytes = response.read()
        try:
            response_data = json.loads(body_bytes.decode()) if body_bytes else {}
        except Exception:
            response_data = {'raw': body_bytes.decode(errors='replace')}
        logger.info("The response: %s", response_data)
        status_code = getattr(response, 'status', 200)

        # Persist SentMessage entries for each returned message
        for m in response_data.get('messages', []):
            recipient = m.get('recipient', {})
            phone = recipient.get('phone') or rdata.get('recipients', [{}])[0].get('phone')
            external_id = m.get('message_id')
            if external_id:
                SentMessage.objects.update_or_create(
                    external_id=external_id,
                    defaults={
                        'phone': phone,
                        'status': None,
                        'provider_response': m
                    }
                )
        return JsonResponse(response_data, status=status_code)
    except Exception:
        logger.exception("Error occurred while sending message")
        return HttpResponseServerError()
    finally:
        if connection:
            try:
                connection.close()
            except Exception:
                logger.debug('Error closing connection', exc_info=True)