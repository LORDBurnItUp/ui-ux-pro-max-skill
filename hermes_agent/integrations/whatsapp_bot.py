"""
Hermes WhatsApp Bot — Twilio WhatsApp API + Flask webhook
Endpoint: POST /whatsapp  (configure in Twilio sandbox)
"""
from __future__ import annotations

import asyncio
import logging

from flask import Flask, Response, request
from twilio.rest import Client
from twilio.twiml.messaging_response import MessagingResponse

from hermes_agent.config.settings import (
    TWILIO_ACCOUNT_SID,
    TWILIO_AUTH_TOKEN,
    TWILIO_WHATSAPP_FROM,
    WHATSAPP_ALLOWED_NUMBERS,
)

logger = logging.getLogger(__name__)


class WhatsAppBot:
    def __init__(self, hermes) -> None:
        self.hermes = hermes
        self.client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
        self.flask_app = Flask("hermes-whatsapp")
        self.flask_app.add_url_rule(
            "/whatsapp", "whatsapp_webhook", self._webhook, methods=["POST"]
        )

    # ── Auth ──────────────────────────────────────────────────────────────────

    def _is_authorized(self, from_number: str) -> bool:
        if not WHATSAPP_ALLOWED_NUMBERS or WHATSAPP_ALLOWED_NUMBERS == [""]:
            return True
        return from_number in WHATSAPP_ALLOWED_NUMBERS

    # ── Webhook ───────────────────────────────────────────────────────────────

    def _webhook(self) -> Response:
        from_number = request.form.get("From", "")
        body = request.form.get("Body", "").strip()

        resp = MessagingResponse()

        if not self._is_authorized(from_number):
            resp.message("Unauthorized.")
            return Response(str(resp), mimetype="application/xml")

        if not body:
            resp.message("Hermes online. Send a message.")
            return Response(str(resp), mimetype="application/xml")

        try:
            loop = asyncio.new_event_loop()
            response_text = loop.run_until_complete(
                self.hermes.think(body, platform="whatsapp")
            )
            loop.close()
        except Exception as exc:
            logger.error("WhatsApp think error: %s", exc)
            response_text = "Hermes encountered an error. Try again."

        # WhatsApp messages max 1600 chars; split if needed
        chunks = [response_text[i : i + 1500] for i in range(0, len(response_text), 1500)]
        for chunk in chunks:
            resp.message(chunk)

        return Response(str(resp), mimetype="application/xml")

    # ── Outbound ──────────────────────────────────────────────────────────────

    def send_message(self, to: str, body: str) -> None:
        """Push an outbound message to a WhatsApp number."""
        to_wa = to if to.startswith("whatsapp:") else f"whatsapp:{to}"
        self.client.messages.create(
            from_=TWILIO_WHATSAPP_FROM,
            to=to_wa,
            body=body,
        )
        logger.info("Sent WhatsApp to %s", to)

    def start(self, host: str = "0.0.0.0", port: int = 5001) -> None:
        logger.info("WhatsApp webhook listening on %s:%d/whatsapp", host, port)
        self.flask_app.run(host=host, port=port, debug=False, use_reloader=False)
