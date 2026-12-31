"""Interfaces to third-party services. Implementations are chosen by environment variables,
so swapping a provider never touches business code. Online payment will plug in here too."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class EmailMessage:
    to: str
    subject: str
    html: str
    text: str


class EmailPort(ABC):
    @abstractmethod
    async def send(self, message: EmailMessage) -> None: ...


@dataclass(frozen=True)
class StoredImage:
    url: str
    provider_id: str
    width: int
    height: int
    format: str


class MediaPort(ABC):
    @abstractmethod
    async def store(self, content: bytes, folder: str, width: int, height: int) -> StoredImage:
        """Store an already validated WebP image."""

    @abstractmethod
    async def delete(self, provider_id: str) -> None: ...
