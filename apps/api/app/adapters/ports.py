"""
Adapter interfaces (Ports).
All third-party services are reached through these abstract base classes.
Concrete implementations are selected via EMAIL_PROVIDER / WHATSAPP_* env vars.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


# ── Email Port ────────────────────────────────────────────────────────────────
@dataclass
class EmailMessage:
    to: str
    subject: str
    html: str
    text: str = ""


class EmailPort(ABC):
    @abstractmethod
    async def send(self, message: EmailMessage) -> None: ...


# ── WhatsApp Port ──────────────────────────────────────────────────────────────
@dataclass
class WhatsAppTemplate:
    to: str  # E.164 phone number
    template_name: str
    language_code: str = "en"
    components: list[dict[str, Any]] | None = None


class WhatsAppPort(ABC):
    @abstractmethod
    async def send_template(self, msg: WhatsAppTemplate) -> str: ...

    @abstractmethod
    def get_chat_link(self, phone: str, message: str = "") -> str: ...


# ── Media Port (Cloudinary) ───────────────────────────────────────────────────
@dataclass
class SignedUploadParams:
    signature: str
    timestamp: int
    cloud_name: str
    api_key: str
    folder: str


class MediaPort(ABC):
    @abstractmethod
    def sign_upload(self, folder: str) -> SignedUploadParams: ...

    @abstractmethod
    async def delete(self, cloudinary_id: str) -> None: ...


# ── Payment Port – Phase 2 stub ───────────────────────────────────────────────
class PaymentPort(ABC):
    @abstractmethod
    async def create_session(self, booking_id: str, amount: int, currency: str) -> str: ...

    @abstractmethod
    async def handle_webhook(self, payload: bytes, signature: str) -> dict[str, Any]: ...


# ── AI Port – Phase 2 stub ────────────────────────────────────────────────────
class AIPort(ABC):
    @abstractmethod
    async def chat(self, messages: list[dict[str, str]]) -> str: ...

