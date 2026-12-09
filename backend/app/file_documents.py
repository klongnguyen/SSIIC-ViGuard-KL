"""Phiên xem trước RAM có TTL/quota/chủ sở hữu; không giữ byte tệp đầu vào."""
from __future__ import annotations

import hashlib
import secrets
import threading
import time
from dataclasses import dataclass

from viguard_engine.document import Document, DocumentRejected, mask_document, read_document
from viguard_engine.ocr_worker import local_ocr


@dataclass
class Entry:
    owner: str
    digest: str
    policy_id: str | None
    policy_digest: str
    document: Document
    expires: float
    timer: threading.Timer


class DocumentSessions:
    ttl = 300
    max_memory = 64 << 20

    def __init__(self):
        self._items: dict[str, Entry] = {}
        self._lock = threading.RLock()

    def put(self, owner, data, document, policy_id, rules):
        with self._lock:
            for key, entry in list(self._items.items()):
                if entry.expires <= time.monotonic():
                    self.remove(key)
            if sum(e.owner == str(owner) for e in self._items.values()) >= 2:
                raise DocumentRejected("Đã có hai phiên xem trước; hãy xóa phiên cũ hoặc chờ 5 phút.")
            used = sum(len(e.document.text.encode()) + sum(len(p.png) for p in e.document.pages)
                       for e in self._items.values())
            needed = len(document.text.encode()) + sum(len(p.png) for p in document.pages)
            if used + needed > self.max_memory:
                raise DocumentRejected("Bộ nhớ xem trước đã đầy; hãy xóa phiên cũ hoặc chờ 5 phút.")
            key = secrets.token_urlsafe(32)
            timer = threading.Timer(self.ttl, self.remove, args=(key,))
            timer.daemon = True
            self._items[key] = Entry(str(owner), hashlib.sha256(data).hexdigest(), policy_id,
                                     policy_hash(rules), document, time.monotonic() + self.ttl, timer)
            timer.start()
            return key

    def get(self, key, owner):
        with self._lock:
            entry = self._items.get(key)
            if entry is None or entry.owner != str(owner) or entry.expires <= time.monotonic():
                raise DocumentRejected("Phiên xem trước không tồn tại hoặc đã hết hạn; hãy quét lại.")
            return entry

    def remove(self, key):
        with self._lock:
            entry = self._items.pop(key, None)
            if entry:
                entry.timer.cancel()


def policy_hash(rules):
    return hashlib.sha256(repr(rules).encode()).hexdigest()


sessions = DocumentSessions()
_pdf_lock = threading.Lock()


def read_file(data, kind):
    with _pdf_lock:
        return read_document(data, kind, local_ocr)


def export_file(document, entities, regions, reviewed):
    with _pdf_lock:
        return mask_document(document, entities, regions, reviewed)
