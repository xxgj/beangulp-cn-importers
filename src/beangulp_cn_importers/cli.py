"""CLI utilities for generating user-owned beangulp import.py files."""

from importlib import resources

import click

TEMPLATES = {
    "icbc-debit": "icbc_debit.py",
    "icbc-credit": "icbc_credit.py",
}


@click.group()
def main() -> None:
    """CLI tools for beangulp-cn-importers."""


@main.command("list")
def list_templates() -> None:
    """List available importer templates."""
    for name in TEMPLATES:
        click.echo(name)


@main.command()
@click.option(
    "--importer",
    type=click.Choice(tuple(TEMPLATES), case_sensitive=False),
    prompt=True,
    help="Importer template to generate.",
)
def init(importer: str) -> None:
    """Print a customizable beangulp import.py template to stdout."""
    template = resources.files("beangulp_cn_importers.templates").joinpath(
        TEMPLATES[importer.lower()]
    )
    click.echo(template.read_text(encoding="utf-8"), nl=False)
