import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

from beancount.core import data
from beangulp.importers import csvbase

from beangulp_cn_importers.icbc import ICBCImporter, NetAmount
from beangulp_cn_importers.templates.icbc_credit import (
    MyICBCCreditImporter as ICBCCreditImporter,
)
from beangulp_cn_importers.templates.icbc_debit import (
    MyICBCDebitImporter as ICBCDebitImporter,
)

FIXTURES = Path(__file__).parent / "fixtures" / "icbc"
DEBIT_CSV = FIXTURES / "hisdetail_debit.csv"
CREDIT_CSV = FIXTURES / "hisdetail_credit.csv"
DEBIT_CARD = "1111****2222"
CREDIT_CARD = "3333****4444"
ACCOUNT = "Assets:Test:ICBC"
CURRENCY = "CNY"


class ICBCImporterTest(unittest.TestCase):
    def test_identify(self):
        importer = ICBCDebitImporter(ACCOUNT, CURRENCY, DEBIT_CARD)

        self.assertTrue(importer.identify(str(DEBIT_CSV)))
        self.assertFalse(importer.identify(str(CREDIT_CSV)))
        self.assertFalse(importer.identify(__file__))

    def test_date(self):
        self.assertEqual(
            ICBCDebitImporter(ACCOUNT, CURRENCY, DEBIT_CARD).date(str(DEBIT_CSV)),
            date(2026, 1, 17),
        )
        self.assertEqual(
            ICBCCreditImporter(ACCOUNT, CURRENCY, CREDIT_CARD).date(str(CREDIT_CSV)),
            date(2026, 2, 3),
        )

    def test_extract_debit(self):
        importer = ICBCDebitImporter(ACCOUNT, CURRENCY, DEBIT_CARD)

        entries = importer.extract(str(DEBIT_CSV), [])
        self.assertEqual(
            [entry.date for entry in entries],
            [
                date(2026, 1, 15),
                date(2026, 1, 16),
                date(2026, 1, 17),
            ],
        )

        expense = entries[0]
        self.assertEqual(expense.payee, "张三")
        self.assertEqual(expense.narration, "手机银行")
        self.assertEqual(
            expense.postings[0].units, data.Amount(Decimal("-1234.50"), "CNY")
        )
        self.assertEqual(expense.meta["filename"], str(DEBIT_CSV))
        self.assertEqual(expense.meta["lineno"], 8)
        self.assertEqual(expense.meta["description"], "跨行汇款")
        self.assertEqual(expense.meta["balances"], "500.00")
        self.assertEqual(expense.meta["payee"], "张三")
        self.assertEqual(expense.meta["payee_account"], "9999****8888")
        self.assertNotIn("details", expense.meta)

        salary = entries[1]
        self.assertEqual(salary.payee, "测试公司")
        self.assertEqual(salary.narration, "代发工资")
        self.assertEqual(salary.meta["details"], "测试工资")
        self.assertEqual(
            salary.postings[0].units, data.Amount(Decimal("8000.00"), "CNY")
        )

        self.assertEqual(entries[2].payee, "测试商户")
        self.assertEqual(entries[2].narration, "测试商户")

    def test_extract_credit(self):
        importer = ICBCCreditImporter(ACCOUNT, CURRENCY, CREDIT_CARD)

        entries = importer.extract(str(CREDIT_CSV), [])
        self.assertEqual(len(entries), 3)

        expense, refund, transfer = entries
        self.assertEqual(expense.payee, "")
        self.assertEqual(expense.narration, "测试商户")
        self.assertEqual(
            expense.postings[0].units, data.Amount(Decimal("-99.90"), "CNY")
        )
        self.assertNotIn("details", expense.meta)

        self.assertEqual(refund.postings[0].units, data.Amount(Decimal("10.00"), "CNY"))
        self.assertEqual(transfer.payee, "李四")
        self.assertEqual(transfer.narration, "手机银行")
        self.assertEqual(transfer.meta["payee"], "李四")
        self.assertEqual(transfer.meta["payee_account"], "8888****7777")

    def test_sort(self):
        importer = ICBCDebitImporter(ACCOUNT, CURRENCY, DEBIT_CARD)
        entries = importer.extract(str(DEBIT_CSV), [])

        importer.sort(entries, reverse=True)

        self.assertEqual(
            [entry.date for entry in entries],
            [
                date(2026, 1, 17),
                date(2026, 1, 16),
                date(2026, 1, 15),
            ],
        )

    def test_sort_can_be_overridden(self):
        class NarrationImporter(ICBCDebitImporter):
            date = ICBCDebitImporter.columns["date"]
            amount = ICBCDebitImporter.columns["amount"]
            description = ICBCDebitImporter.columns["description"]
            narration = ICBCDebitImporter.columns["narration"]
            balances = ICBCDebitImporter.columns["balances"]
            payee = ICBCDebitImporter.columns["payee"]
            payee_account = ICBCDebitImporter.columns["payee_account"]
            details = ICBCDebitImporter.columns["details"]

            def sort(self, entries: data.Entries, reverse: bool = False) -> None:
                entries.sort(key=lambda entry: entry.narration, reverse=reverse)

        importer = NarrationImporter(ACCOUNT, CURRENCY, DEBIT_CARD)
        entries = importer.extract(str(DEBIT_CSV), [])

        importer.sort(entries)

        self.assertEqual(
            [entry.narration for entry in entries],
            sorted(entry.narration for entry in entries),
        )

    def test_classification_hook_adds_counter_posting(self):
        def classify(extracted, existing):
            for _, entries, _, importer in extracted:
                if not isinstance(importer, ICBCImporter):
                    continue
                for index, entry in enumerate(entries):
                    source = entry.postings[0]
                    units = source.units
                    counter = data.Posting(
                        "Expenses:Test",
                        data.Amount(-units.number, units.currency),
                        None,
                        None,
                        None,
                        None,
                    )
                    entries[index] = entry._replace(
                        postings=[source, counter, *entry.postings[1:]]
                    )
            return extracted

        importer = ICBCDebitImporter(ACCOUNT, CURRENCY, DEBIT_CARD)
        entries = importer.extract(str(DEBIT_CSV), [])
        extracted = [(str(DEBIT_CSV), entries, ACCOUNT, importer)]

        classify(extracted, [])
        expense = entries[0]

        self.assertEqual(len(expense.postings), 2)
        self.assertEqual(expense.postings[0].account, ACCOUNT)
        self.assertEqual(
            expense.postings[0].units, data.Amount(Decimal("-1234.50"), "CNY")
        )
        self.assertEqual(expense.postings[1].account, "Expenses:Test")
        self.assertEqual(
            expense.postings[1].units, data.Amount(Decimal("1234.50"), "CNY")
        )

    def test_finalize_adds_counter_posting(self):
        class CategorizingICBCDebitImporter(ICBCImporter):
            date = csvbase.Date("交易日期")
            description = csvbase.Column("摘要")
            details = csvbase.Column("交易详情")
            narration = csvbase.Column("交易场所")
            amount = NetAmount("记账金额(收入)", "记账金额(支出)")
            balances = csvbase.Column("余额")
            payee = csvbase.Column("对方户名")
            payee_account = csvbase.Column("对方账户")

            def finalize(self, txn, row):
                if row.payee != "张三":
                    return txn
                source = txn.postings[0]
                return txn._replace(
                    postings=[
                        source,
                        data.Posting(
                            "Expenses:Test",
                            data.Amount(-source.units.number, source.units.currency),
                            None,
                            None,
                            None,
                            None,
                        ),
                    ]
                )

        importer = CategorizingICBCDebitImporter(ACCOUNT, CURRENCY, DEBIT_CARD)
        entries = importer.extract(str(DEBIT_CSV), [])

        self.assertEqual(len(entries[0].postings), 2)
        self.assertEqual(entries[0].postings[1].account, "Expenses:Test")
        self.assertEqual(
            entries[0].postings[1].units, data.Amount(Decimal("1234.50"), "CNY")
        )
        self.assertEqual(len(entries[1].postings), 1)

    def test_net_amount_handles_dash_empty_and_none(self):
        col = NetAmount("收入", "支出")
        self.assertEqual(col.parse("-", "-"), Decimal(0))
        self.assertEqual(col.parse("", None), Decimal(0))
        self.assertEqual(col.parse("1,234.50\t", "-"), Decimal("1234.50"))
        self.assertEqual(col.parse("-", "99.90\t"), Decimal("-99.90"))

    def test_identify_handles_fullwidth_colon_and_no_prefix_match(self):
        importer = ICBCDebitImporter(ACCOUNT, CURRENCY, "1111****22")
        self.assertFalse(importer.identify(str(DEBIT_CSV)))

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".csv", encoding="utf-8"
        ) as tmp:
            tmp.write("明细查询文件下载\n\n卡号：1111****2222\n")
            tmp.flush()
            self.assertTrue(
                ICBCDebitImporter(ACCOUNT, CURRENCY, DEBIT_CARD).identify(tmp.name)
            )

    def test_minimal_subclass_without_optional_columns(self):
        class MinimalICBCImporter(ICBCImporter):
            date = csvbase.Date("交易日期")
            amount = NetAmount("记账金额(收入)", "记账金额(支出)")
            narration = csvbase.Column("交易场所")

        importer = MinimalICBCImporter(ACCOUNT, CURRENCY, DEBIT_CARD)
        entries = importer.extract(str(DEBIT_CSV), [])
        self.assertEqual(len(entries), 3)
        self.assertNotIn("details", entries[0].meta)
        self.assertNotIn("balances", entries[0].meta)


if __name__ == "__main__":
    unittest.main()
