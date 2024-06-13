import csv
import os
import zipfile
from typing import Optional

import typer
from rich import print as rprint
from rich.console import Console
from rich.progress import BarColumn, Progress, TextColumn, TimeElapsedColumn
from rich.table import Table as RichTable
from sqlalchemy import MetaData, Table

from . import queries
from .db import create_engine_and_session, create_schema_from_meta, summarize_sql_tables
from .summarize import extract_name_from_term, summarize_tables
from .utils import read_config

app = typer.Typer()
console = Console()


def get_default_db_url(dwca_path):
    base_name = os.path.splitext(os.path.basename(dwca_path))[0]
    return f"sqlite:///{base_name}.db"


def insert_data_from_zip(engine, session, zip_ref, tables, batch_size):
    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[progress.completed]{task.completed} rows"),
        TimeElapsedColumn(),
    ) as progress:
        for table_name, file, columns in tables:
            table = Table(
                table_name, MetaData(), autoload_with=engine, extend_existing=True
            )
            task = progress.add_task(f"[cyan]Inserting data into {table_name}...")
            _schema_fields = [  # noqa: F841
                extract_name_from_term(col) for idx, col in columns if col is not None
            ]

            with zip_ref.open(file) as file:
                reader = csv.reader(
                    file.read().decode("utf-8").splitlines(), delimiter="\t"
                )
                rows = []
                row_count = 0
                # Skip header row
                _first_row = next(reader)  # noqa:  F841

                for line in reader:
                    data = {
                        extract_name_from_term(col): line[int(idx)]
                        for idx, col in columns
                        if idx is not None and int(idx) < len(line)
                    }
                    rows.append(data)
                    if len(rows) >= batch_size:  # Batch size for bulk insert
                        session.execute(table.insert(), rows)
                        session.commit()
                        row_count += len(rows)
                        progress.update(task, advance=len(rows))
                        rows = []
                if rows:
                    session.execute(table.insert(), rows)
                    session.commit()
                    row_count += len(rows)
                    progress.update(task, advance=len(rows))
            progress.update(task, completed=row_count)
            progress.remove_task(task)
            rprint(f"[green]Inserted {row_count} rows into {table_name}.[/green]")


def display_query_results(session):
    queries_to_run = [
        ("Count Occurrences per Taxon", queries.count_occurrences_per_taxon),
        ("Count Multimedia per Taxon", queries.count_multimedia_per_taxon),
        ("Highest Occurrences", queries.highest_occurrences),
        ("Highest Multimedia Entries", queries.highest_multimedia),
        ("Family Summary", queries.family_summary),
    ]

    for description, query_func in queries_to_run:
        result = query_func(session)
        table = RichTable(title=description)
        if result:
            first_row = result[0]
            keys = first_row._fields
            for key in keys:
                table.add_column(key)
            for row in result:
                table.add_row(*[str(getattr(row, key)) for key in keys])
        else:
            table.add_column("No data found")
        console.print(table)


def display_random_samples(session):
    samples = queries.random_sample_from_all_tables(session)
    max_columns = 10  # Define a limit for the number of columns to display
    for table_name, result in samples.items():
        table = RichTable(title=f"Random Sample from {table_name}")
        if result:
            first_row = result[0]
            keys = first_row._fields
            display_keys = keys[:max_columns]
            hidden_columns = len(keys) - max_columns
            for key in display_keys:
                table.add_column(key)
            if hidden_columns > 0:
                table.add_column(f"[dim]{hidden_columns} more columns hidden[/dim]")
            for row in result:
                table.add_row(*[str(getattr(row, key)) for key in display_keys])
            # add a column to show the number of hidden columns
        else:
            table.add_column("No data found")
        console.print(table)


@app.command()
def convert(dwca_path: str, db_url: Optional[str] = None, batch_size: int = 1000):
    if db_url is None:
        db_url = get_default_db_url(dwca_path)

    rprint(f"[cyan]Starting conversion of DwC-A file to database:[/cyan] {db_url}")

    config = read_config()  # noqa
    zip_ref = zipfile.ZipFile(dwca_path, "r")
    tables = summarize_tables(zip_ref, "meta.xml")

    engine, session = create_engine_and_session(db_url)

    rprint("[cyan]Creating schema...[/cyan]")
    create_schema_from_meta(engine, tables)

    rprint("[cyan]Inserting data...[/cyan]")
    insert_data_from_zip(engine, session, zip_ref, tables, batch_size)

    rprint("[cyan]Summarizing SQL tables...[/cyan]")
    summarize_sql_tables(engine, session)

    rprint("[cyan]Displaying Query Results...[/cyan]")
    display_query_results(session)

    rprint("[cyan]Displaying Random Samples...[/cyan]")
    display_random_samples(session)

    rprint("[green]Conversion completed successfully![/green]")

    rprint(f"[cyan]Database URL:[/cyan] {db_url}")


@app.command()
def sample(db_url: str):
    engine, session = create_engine_and_session(db_url)
    rprint("[cyan]Displaying Random Samples...[/cyan]")
    display_random_samples(session)
    rprint("[green]Random samples displayed successfully![/green]")


if __name__ == "__main__":
    app()
