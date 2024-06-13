import locale
import os
import xml.etree.ElementTree as ET
import zipfile
from urllib.parse import urlparse

import humanize
import typer
from rich import print as rprint
from rich.console import Console
from rich.table import Table

from .utils import read_config, update_config

app = typer.Typer()

console = Console()

locale.setlocale(locale.LC_ALL, "")

DEFAULT_AVERAGE_LINE_LENGTH = 300


def human_readable_size(size):
    return humanize.naturalsize(size, binary=True)


def human_readable_number(number):
    return humanize.intcomma(number)


def estimate_line_count(file_size, average_line_length):
    return file_size // average_line_length


def read_average_line_lengths(config):
    if "average_line_lengths" in config:
        return {k: int(v) for k, v in config["average_line_lengths"].items()}
    return {}


def write_average_line_lengths(config, average_line_lengths):
    if "average_line_lengths" not in config:
        config["average_line_lengths"] = {}
    config["average_line_lengths"].update(
        {k: str(int(v)) for k, v in average_line_lengths.items()}
    )
    update_config(config)


def summarize_zip(zip_ref, average_line_lengths):
    file_info_list = zip_ref.infolist()
    root_files = []
    dir_files = {}

    for file_info in file_info_list:
        filepath = file_info.filename
        if "/" not in filepath:
            root_files.append((filepath, file_info.file_size))
        else:
            directory = filepath.split("/")[0]
            if directory not in dir_files:
                dir_files[directory] = []
            dir_files[directory].append((filepath, file_info.file_size))

    table = Table(title="Summary of the Zip File")
    table.add_column("Path", justify="left", style="cyan")
    table.add_column("Size", justify="right", style="green")
    table.add_column("Estimated Lines", justify="right", style="yellow")

    for filepath, size in root_files:
        average_line_length = average_line_lengths.get(
            filepath, DEFAULT_AVERAGE_LINE_LENGTH
        )
        table.add_row(
            filepath,
            human_readable_size(size),
            human_readable_number(estimate_line_count(size, int(average_line_length))),
        )

    for directory, files in dir_files.items():
        if len(files) > 5:
            for filepath, size in files[:5]:
                average_line_length = average_line_lengths.get(
                    filepath, DEFAULT_AVERAGE_LINE_LENGTH
                )
                table.add_row(
                    filepath,
                    human_readable_size(size),
                    human_readable_number(
                        estimate_line_count(size, int(average_line_length))
                    ),
                )
            table.add_row(
                f"{directory}/", f"{len(files)} files (sample shown above)", "-"
            )
        else:
            for filepath, size in files:
                average_line_length = average_line_lengths.get(
                    filepath, DEFAULT_AVERAGE_LINE_LENGTH
                )
                table.add_row(
                    filepath,
                    human_readable_size(size),
                    human_readable_number(
                        estimate_line_count(size, int(average_line_length))
                    ),
                )

    console.print(table)
    rprint(
        f"[cyan]Total files:[/cyan] {human_readable_number(len(root_files) + sum(len(files) for files in dir_files.values()))}"
    )
    rprint(f"[cyan]Total directories:[/cyan] {human_readable_number(len(dir_files))}")


def extract_name_from_term(term):
    return term.split("/")[-1]


def extract_table_name_from_rowtype(rowtype):
    return rowtype.split("/")[-1].lower()


def extract_table_name_from_filename(filename):
    return urlparse(filename).path.split("/")[-1].split(".")[0].lower()


def parse_meta_xml(zip_ref, meta_filename):
    rprint("[cyan]Parsing meta.xml to get table definitions.[/cyan]")
    with zip_ref.open(meta_filename) as meta_file:
        tree = ET.parse(meta_file)
    root = tree.getroot()

    namespace = {"dwc": "http://rs.tdwg.org/dwc/text/"}

    tables = []
    core = root.find("dwc:core", namespace)
    if core is not None:
        filename = core.find("dwc:files/dwc:location", namespace).text
        table_name = extract_table_name_from_filename(filename)

        columns = []
        for field in core.findall("dwc:field", namespace):
            index = field.get("index")
            term = field.get("term")
            column_name = extract_name_from_term(term)
            columns.append((index, column_name))
        tables.append((table_name, filename, columns))

    for extension in root.findall("dwc:extension", namespace):
        filename = extension.find("dwc:files/dwc:location", namespace).text
        table_name = extract_table_name_from_filename(filename)
        columns = []
        for field in extension.findall("dwc:field", namespace):
            index = field.get("index")
            term = field.get("term")
            column_name = extract_name_from_term(term)
            columns.append((index, column_name))
        tables.append((table_name, filename, columns))

    if not tables:
        rprint("[yellow]No tables found in meta.xml.[/yellow]")
    else:
        rprint("[cyan]Finished parsing meta.xml.[/cyan]")
        rprint("[cyan]Summary of tables and columns discovered:[/cyan]")
        table = Table(title="Tables and Columns")
        table.add_column("Table", justify="left", style="cyan")
        table.add_column("File", justify="left", style="magenta")
        table.add_column("Columns", justify="left", style="green")
        for table_name, filename, columns in tables:
            column_info = ", ".join([f"{name}" for _, name in columns])
            table.add_row(table_name, filename, column_info)
        console.print(table)

    return tables


@app.command()
def summarize(dwca_path: str):
    config = read_config()
    average_line_lengths = read_average_line_lengths(config)
    dwca_size = os.path.getsize(dwca_path)
    rprint(
        f"[cyan]Starting processing of DwC-A file:[/cyan] {dwca_path} ({human_readable_size(dwca_size)})"
    )

    with zipfile.ZipFile(dwca_path, "r") as zip_ref:
        summarize_zip(zip_ref, average_line_lengths)

        meta_filename = "meta.xml"
        tables = parse_meta_xml(zip_ref, meta_filename)

    rprint("[cyan]Processing completed.[/cyan]")


@app.command()
def calculate_avg_line_length(dwca_path: str):
    rprint(
        f"[cyan]Calculating average line length in .txt files within the DwC-A file:[/cyan] {dwca_path}"
    )

    total_lines = {}
    total_length = {}

    with zipfile.ZipFile(dwca_path, "r") as zip_ref:
        for file_info in zip_ref.infolist():
            if file_info.filename.endswith(".txt"):
                filename = os.path.basename(file_info.filename)
                with zip_ref.open(file_info.filename) as file:
                    lines = 0
                    length = 0
                    for line in file:
                        lines += 1
                        length += len(line)
                    total_lines[filename] = total_lines.get(filename, 0) + lines
                    total_length[filename] = total_length.get(filename, 0) + length
                    rprint(
                        f"[cyan]File:[/cyan] {file_info.filename} - [yellow]Lines:[/yellow] {human_readable_number(lines)}, [yellow]Total Length:[/yellow] {human_readable_number(length)}"
                    )

    average_line_lengths = {
        filename: total_length[filename] // total_lines[filename]
        for filename in total_lines
        if total_lines[filename] > 0
    }
    for filename, avg_length in average_line_lengths.items():
        rprint(
            f"[cyan]Average line length for {filename}:[/cyan] {human_readable_number(avg_length)} bytes"
        )
    config = read_config()
    write_average_line_lengths(config, average_line_lengths)


if __name__ == "__main__":
    app()
