# beangulp-cn-importers

[Beangulp](https://github.com/beancount/beangulp) importers for Chinese financial institutions.

## Usage

```sh
uv init my-beangulp && \
cd my-beangulp && \
uv add beangulp-cn-importers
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

## Tests

```sh
uv run python -m unittest
```
