import importlib.util
import tempfile
import unittest
from pathlib import Path

from click.testing import CliRunner

from beangulp_cn_importers.cli import main

FIXTURES = Path(__file__).parent / "fixtures" / "icbc"
DEBIT_CSV = FIXTURES / "hisdetail_debit.csv"
CREDIT_CSV = FIXTURES / "hisdetail_credit.csv"
DEBIT_CARD = "1111****2222"
CREDIT_CARD = "3333****4444"


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class CLIInitTest(unittest.TestCase):
    def setUp(self):
        self.runner = CliRunner()

    def test_init_generates_full_commented_subclass(self):
        result = self.runner.invoke(main, ["init", "--importer", "icbc-debit"])
        self.assertEqual(result.exit_code, 0, msg=result.output)

        source = result.output
        self.assertIn("class MyICBCDebitImporter(ICBCImporter):", source)
        self.assertIn('date = csvbase.Date("交易日期")', source)
        self.assertIn('details = csvbase.Column("交易详情")', source)
        self.assertIn('amount = NetAmount("记账金额(收入)", "记账金额(支出)")', source)
        self.assertIn("def metadata(", source)
        self.assertIn("return super().metadata(filepath, lineno, row)", source)
        self.assertIn("def sort(", source)
        self.assertIn("def deduplicate(", source)

        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "import.py"
            output.write_text(source, encoding="utf-8")
            module = load_module(output, "generated_icbc_debit_import")
            importer = module.MyICBCDebitImporter("Assets:Test:ICBC", "CNY", DEBIT_CARD)
            entries = importer.extract(str(DEBIT_CSV), [])
            self.assertEqual(len(entries), 3)
            self.assertEqual(entries[0].meta["description"], "跨行汇款")
            self.assertEqual(entries[1].meta["details"], "测试工资")

            importer.sort(entries, reverse=True)
            importer.deduplicate(entries, [])

    def test_init_credit_omits_debit_only_details_field(self):
        result = self.runner.invoke(main, ["init", "--importer", "icbc-credit"])
        self.assertEqual(result.exit_code, 0, msg=result.output)

        source = result.output
        self.assertIn("class MyICBCCreditImporter(ICBCImporter):", source)
        self.assertIn('date = csvbase.Date("交易日期")', source)
        self.assertNotIn("交易详情", source)

        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "import.py"
            output.write_text(source, encoding="utf-8")
            module = load_module(output, "generated_icbc_credit_import")
            importer = module.MyICBCCreditImporter(
                "Liabilities:Test:ICBC", "CNY", CREDIT_CARD
            )
            entries = importer.extract(str(CREDIT_CSV), [])
            self.assertEqual(len(entries), 3)
            self.assertNotIn("details", entries[0].meta)

    def test_list_templates(self):
        result = self.runner.invoke(main, ["list"])
        self.assertEqual(result.exit_code, 0, msg=result.output)
        self.assertEqual(result.output.splitlines(), ["icbc-debit", "icbc-credit"])

    def test_init_prompts_for_importer(self):
        result = self.runner.invoke(main, ["init"], input="icbc-debit\n")
        self.assertEqual(result.exit_code, 0, msg=result.output)
        self.assertIn("class MyICBCDebitImporter", result.output)


if __name__ == "__main__":
    unittest.main()
