"""Deterministic UTF-8 text extractor with byte-accurate span offsets."""
import hashlib
import uuid


class Utf8TextExtractor:
    extractor_id = "epli.utf8-text"
    version = "1.0.0"

    def extract(self, raw_bytes, query):
        text = raw_bytes.decode("utf-8")
        encoded = text.encode("utf-8")
        needle = query.encode("utf-8")
        if not needle:
            return []
        spans = []
        start = 0
        while True:
            offset = encoded.find(needle, start)
            if offset < 0:
                break
            end = offset + len(needle)
            matched = encoded[offset:end]
            spans.append({
                "span_id": str(uuid.uuid4()),
                "source_sha256": hashlib.sha256(raw_bytes).hexdigest(),
                "byte_start": offset,
                "byte_end": end,
                "text": matched.decode("utf-8"),
                "span_sha256": hashlib.sha256(matched).hexdigest(),
                "extractor_id": self.extractor_id,
                "extractor_version": self.version,
            })
            start = end
        return spans
