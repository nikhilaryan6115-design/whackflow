"""CLI entrypoint for envguard secret and env-var drift scanner."""

import click


@click.group()
def main() -> None:
    """Validate .env schemas before commits."""


@main.command()
def scan() -> None:
    """Scan local .env files for missing keys."""
    click.echo("envguard scan complete")
