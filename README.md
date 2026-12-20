# beangulp-cn-importers

[Beangulp](https://github.com/beancount/beangulp) importers for Chinese financial institutions.

## Supported Importers

| Template      | Institution                     | Format                                |
| ---           | ---                             | ---                                   |
| `icbc-debit`  | ICBC (中国工商银行) debit card  | Online banking CSV (`hisdetail*.csv`) |
| `icbc-credit` | ICBC (中国工商银行) credit card | Online banking CSV (`hisdetail*.csv`) |

## Usage

```sh
uv init my-beangulp && \
cd my-beangulp && \
uv add beangulp-cn-importers
```

List available templates:

```sh
beangulp-cn-importers list
```

Generate a customizable `import.py` from a built-in template:

```sh
# Interactive prompt for the importer template
beangulp-cn-importers init

# Specify the template and redirect output to a file
beangulp-cn-importers init --importer icbc-debit > import.py
```

Run extraction with the generated script:

```sh
python import.py extract ~/Downloads/hisdetail*.csv
```

### Customizing `import.py`

The generated subclass lets you keep only the optional columns you care about
and override Beangulp hooks such as `metadata()`, `finalize()`, `sort()`, and
`deduplicate()`. For example, to add a counter posting in `finalize()`:

```python
def finalize(self, txn, row):
    txn.postings.append(
        data.Posting(
            "Expenses:Uncategorized",
            -txn.postings[0].units,
            None,
            None,
            None,
            None,
        )
    )
    return txn
```

## Development

```sh
uv run python -m unittest -v
uv run ruff check .
```
