"""Transient info and persistent warning/error messages for the TFT."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Dict, Iterable, Optional

INFO = "info"
WARNING = "warning"
ERROR = "error"

_RANK = {INFO: 1, WARNING: 2, ERROR: 3}


def _normalize_error_text(text: str) -> str:
    cleaned = text.lower().replace('"', "").replace("'", "")
    cleaned = re.sub(r"\s*:\s*", ":", cleaned)
    return " ".join(cleaned.split())


@dataclass
class Message:
    text: str
    severity: str = INFO
    source: str = ""
    expires_at: float = 0.0
    revision: int = 0

    @property
    def persistent(self) -> bool:
        return self.expires_at <= 0.0


class MessageCenter:
    def __init__(
        self,
        ignored_errors: Iterable[str] = (),
        error_auto_dismiss_sec: int = 0,
    ) -> None:
        self._messages: Dict[str, Message] = {}
        self._ignored = tuple(
            normalized
            for item in ignored_errors
            if (normalized := _normalize_error_text(str(item)))
        )
        self._error_auto_dismiss = max(0, int(error_auto_dismiss_sec))
        self.revision = 0

    def configure(
        self, ignored_errors: Iterable[str], error_auto_dismiss_sec: int
    ) -> None:
        self._ignored = tuple(
            normalized
            for item in ignored_errors
            if (normalized := _normalize_error_text(str(item)))
        )
        self._error_auto_dismiss = max(0, int(error_auto_dismiss_sec))

    @property
    def current(self) -> Optional[Message]:
        if not self._messages:
            return None
        return max(
            self._messages.values(),
            key=lambda message: (_RANK[message.severity], message.revision),
        )

    def info(
        self, text: str, source: str = "", timeout: float = 6.0,
        now: Optional[float] = None, long_timeout: Optional[float] = None
    ) -> bool:
        text = text.strip()
        if not text or self._ignored_error(text):
            return False
        key = source or text
        existing = self._messages.get(key)
        if existing is not None and existing.severity != INFO:
            return False
        current_time = now if now is not None else time.monotonic()
        if len(text) > 120:
            timeout = max(timeout, long_timeout if long_timeout is not None else 10.0)
        if existing is not None and existing.text == text:
            existing.expires_at = current_time + timeout
            return False
        self._messages[key] = Message(
            text, INFO, source, current_time + timeout, self.revision + 1
        )
        self.revision += 1
        return True

    def warning(
        self,
        text: str,
        source: str = "",
        now: Optional[float] = None,
        timeout: Optional[float] = None,
    ) -> bool:
        text = text.strip()
        if not text or self._ignored_error(text):
            return False
        expires_at = 0.0
        if timeout is not None and timeout > 0:
            expires_at = (now if now is not None else time.monotonic()) + timeout
        return self._persistent(WARNING, text, source, expires_at)

    def error(
        self,
        text: str,
        source: str = "",
        now: Optional[float] = None,
        sticky: bool = False,
    ) -> bool:
        text = text.strip()
        if not text or self._ignored_error(text):
            return False
        current_time = now if now is not None else time.monotonic()
        if sticky or self._error_auto_dismiss <= 0:
            expires_at = 0.0
        else:
            expires_at = current_time + self._error_auto_dismiss
        return self._persistent(ERROR, text, source, expires_at)

    def dismiss(self) -> bool:
        current = self.current
        if current is None:
            return False
        self._messages.pop(current.source or current.text, None)
        self.revision += 1
        return True

    def clear_source(self, source: str) -> bool:
        if source not in self._messages:
            return False
        self._messages.pop(source)
        self.revision += 1
        return True

    def tick(self, now: Optional[float] = None) -> bool:
        current_time = now if now is not None else time.monotonic()
        expired = [
            key
            for key, message in self._messages.items()
            if message.expires_at > 0 and current_time >= message.expires_at
        ]
        for key in expired:
            self._messages.pop(key, None)
        if expired:
            self.revision += 1
            return True
        return False

    def _ignored_error(self, text: str) -> bool:
        lowered = _normalize_error_text(text)
        return any(item in lowered for item in self._ignored)

    def _persistent(
        self, severity: str, text: str, source: str, expires_at: float
    ) -> bool:
        key = source or text
        existing = self._messages.get(key)
        if existing is not None:
            if existing.text == text and existing.severity == severity:
                return False
            if _RANK[existing.severity] > _RANK[severity]:
                return False
        self._messages[key] = Message(
            text, severity, source, expires_at, self.revision + 1
        )
        self.revision += 1
        return True
