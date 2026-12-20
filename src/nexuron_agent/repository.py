"""Read-only repository loader for the unmodified Nexuron synthetic enterprise dataset."""

from __future__ import annotations

import hashlib
import json
from decimal import Decimal
from pathlib import Path

from .models import RawDocument, TravelRecord


def default_data_dir() -> Path:
    """Resolve the repository's data/ directory relative to this package."""
    return Path(__file__).resolve().parents[2] / "data"


class EnterpriseRepository:
    """Immutable, hash-verified loader for D1–D6 documents and T1–T2 travel ledger."""

    def __init__(self, data_dir: Path | str | None = None) -> None:
        self.data_dir = Path(data_dir) if data_dir else default_data_dir()
        self._documents: dict[str, RawDocument] = {}
        self._travel_records: dict[str, TravelRecord] = {}
        self._dataset_digest: str = ""
        self._load()

    def _load(self) -> None:
        docs_dir = self.data_dir / "documents"
        ledger_path = self.data_dir / "travel_ledger.json"
        if not docs_dir.is_dir():
            raise FileNotFoundError(f"Documents directory not found: {docs_dir}")
        if not ledger_path.is_file():
            raise FileNotFoundError(f"Travel ledger not found: {ledger_path}")

        digest_builder = hashlib.sha256()

        for path in sorted(docs_dir.glob("*.txt")):
            raw_bytes = path.read_bytes()
            file_hash = hashlib.sha256(raw_bytes).hexdigest()
            digest_builder.update(path.name.encode("utf-8"))
            digest_builder.update(file_hash.encode("utf-8"))

            text = raw_bytes.decode("utf-8").strip()
            first_line = text.splitlines()[0] if text else path.stem
            if "|" in first_line:
                doc_id_part, title_part = first_line.split("|", 1)
                doc_id = doc_id_part.strip()
                title = title_part.strip()
            else:
                doc_id = path.stem.strip()
                title = doc_id

            self._documents[doc_id] = RawDocument(
                doc_id=doc_id,
                title=title,
                content=text,
                source_path=str(path.relative_to(self.data_dir)).replace("\\", "/"),
                sha256=file_hash,
            )

        ledger_bytes = ledger_path.read_bytes()
        ledger_hash = hashlib.sha256(ledger_bytes).hexdigest()
        digest_builder.update(b"travel_ledger.json")
        digest_builder.update(ledger_hash.encode("utf-8"))

        rows = json.loads(ledger_bytes.decode("utf-8"))
        for row in rows:
            record = TravelRecord(
                record_id=str(row["record_id"]),
                trip_id=str(row["trip_id"]),
                nights=int(row["nights"]),
                nightly_rate_inr=Decimal(str(row["nightly_rate_INR"])),
                other_expenses_inr=Decimal(str(row["other_expenses_INR"])),
                approval=bool(row["approval"]),
                receipt_present=row.get("receipt_present"),
                claim_date=row.get("claim_date"),
                trip_completion_date=row.get("trip_completion_date"),
            )
            self._travel_records[record.trip_id] = record

        self._dataset_digest = digest_builder.hexdigest()

    @property
    def dataset_digest(self) -> str:
        return self._dataset_digest

    def list_documents(self) -> tuple[RawDocument, ...]:
        return tuple(self._documents[k] for k in sorted(self._documents))

    def get_document(self, doc_id: str) -> RawDocument | None:
        return self._documents.get(doc_id.upper().strip())

    def list_travel_records(self) -> tuple[TravelRecord, ...]:
        return tuple(
            self._travel_records[k] for k in sorted(self._travel_records)
        )

    def get_travel_record(self, identifier: str) -> TravelRecord | None:
        normalized = identifier.upper().strip()
        if normalized in self._travel_records:
            return self._travel_records[normalized]
        for rec in self._travel_records.values():
            if rec.record_id.upper() == normalized:
                return rec
        return None
