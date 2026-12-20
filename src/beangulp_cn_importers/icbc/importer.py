"""Beangulp importer for ICBC online-banking CSV exports (hisdetail*.csv)."""

import re
from decimal import Decimal

from beangulp.importers import csvbase

__all__ = [
    "ICBCImporter",
    "NetAmount",
]

_OPTIONAL_META_FIELDS = (
    "balances",
    "description",
    "details",
    "narration",
    "payee",
    "payee_account",
)


class NetAmount(csvbase.Column):
    def parse(self, income: str | None, expense: str | None) -> Decimal:
        return self._to_decimal(income) - self._to_decimal(expense)

    @staticmethod
    def _to_decimal(value: str | None) -> Decimal:
        if not value:
            return Decimal(0)
        cleaned = value.replace(",", "").strip()
        if not cleaned or cleaned == "-":
            return Decimal(0)
        return Decimal(cleaned)


class ICBCImporter(csvbase.Importer):
    """Shared parser for the ICBC debit-card and credit-card CSV layouts."""

    skiplines = 6

    def __init__(self, account: str, currency: str, card: str) -> None:
        super().__init__(account, currency)
        self.card = card

    def identify(self, filepath: str) -> bool:
        if not filepath.lower().endswith(".csv"):
            return False
        try:
            with open(filepath, encoding=self.encoding, errors="replace") as fd:
                head = fd.read(1024)
        except OSError:
            return False
        card_pattern = rf"卡号\s*[:：]\s*{re.escape(self.card)}(?![0-9*])"
        return "明细查询文件下载" in head and re.search(card_pattern, head) is not None

    def read(self, filepath: str):
        for row in super().read(filepath):
            if row and row[0].strip()[:4].isdigit():
                yield row

    def metadata(self, filepath: str, lineno: int, row) -> dict:
        meta = super().metadata(filepath, lineno, row)
        for field in _OPTIONAL_META_FIELDS:
            value = getattr(row, field, None)
            if isinstance(value, str):
                stripped = value.strip()
                if stripped:
                    meta[field] = stripped
        return meta
