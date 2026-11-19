"""
WhatsApp adapter – click-to-chat links (Phase 1) + Cloud API templates (Phase 1 webhooks).
"""
from __future__ import annotations

import logging
from urllib.parse import quote

import httpx

from app.adapters.ports import WhatsAppPort, WhatsAppTemplate
from app.core.config import settings

logger = logging.getLogger(__name__)

_GRAPH_URL = "https://graph.facebook.com/v19.0"


class WhatsAppAdapter(WhatsAppPort):
    async def send_template(self, msg: WhatsAppTemplate) -> str:
        """
        Send a pre-approved WhatsApp template message via the Cloud API.
        Returns the WhatsApp message ID on success.
        """
        body: dict = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": msg.to,
            "type": "template",
            "template": {
                "name": msg.template_name,
                "language": {"code": msg.language_code},
            },
        }
        if msg.components:
            body["template"]["components"] = msg.components

        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(
                f"{_GRAPH_URL}/{settings.WHATSAPP_PHONE_ID}/messages",
                headers={"Authorization": f"Bearer {settings.WHATSAPP_CLOUD_API_TOKEN}"},
                json=body,
            )

        if resp.status_code != 200:
            logger.error("WhatsApp API error %s: %s", resp.status_code, resp.text)
            raise RuntimeError(f"WhatsApp delivery failed: {resp.status_code}")

        data = resp.json()
        return data.get("messages", [{}])[0].get("id", "")

    def get_chat_link(self, phone: str, message: str = "") -> str:
        """Return a wa.me click-to-chat URL."""
        clean = phone.lstrip("+").replace(" ", "")
        if message:
            return f"https://wa.me/{clean}?text={quote(message)}"
        return f"https://wa.me/{clean}"

