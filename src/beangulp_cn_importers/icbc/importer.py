"""Beangulp importer for ICBC online-banking CSV exports (hisdetail*.csv)."""

from decimal import Decimal

from beangulp.importers import csvbase

__all__ = [
    "ICBCImporter",
    "NetAmount",
]


class NetAmount(csvbase.Column):
    def parse(self, income, expense):
        income = self._to_decimal(income)
        expense = self._to_decimal(expense)
        return income - expense

    @staticmethod
    def _to_decimal(value):
        return Decimal(value.replace(",", "").strip() or "0")


class ICBCImporter(csvbase.Importer):
    """Shared parser for the ICBC debit-card and credit-card CSV layouts."""

    skiplines = 6

    def __init__(self, account: str, currency, card: str) -> None:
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
        return "明细查询文件下载" in head and f"卡号: {self.card}" in head

    def read(self, filepath: str):
        for row in super().read(filepath):
            if row and row[0].strip()[:4].isdigit():
                yield row

    def metadata(self, filepath: str, lineno: int, row) -> dict:
        meta = super().metadata(filepath, lineno, row)
        fields = {
            "balances": row.balances,
            "description": row.description,
            "details": row.details,
            "narration": row.narration,
            "payee": row.payee,
            "payee_account": row.payee_account,
        }
        meta.update({k: v.strip() for k, v in fields.items() if v.strip()})
        return meta
