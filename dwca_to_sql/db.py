import sqlalchemy as sa
from sqlalchemy import create_engine, MetaData, Table, Column, Integer, String, select, func
from sqlalchemy.orm import sessionmaker
from rich.console import Console
from rich import print as rprint

console = Console()

def create_engine_and_session(db_url):
    engine = create_engine(db_url)
    Session = sessionmaker(bind=engine)
    session = Session()
    return engine, session

def create_table(metadata, table_name, columns):
    cols = [Column('id', Integer, primary_key=True, autoincrement=True)]
    for idx, col_name in columns:
        cols.append(Column(col_name, String))

    table = Table(table_name, metadata, *cols, extend_existing=True)
    return table

def create_schema_from_meta(engine, tables):
    metadata = MetaData()
    metadata.bind = engine
    created_tables = []
    for table_name, file, columns in tables:
        table = create_table(metadata, table_name, columns)
        created_tables.append(table)

    metadata.create_all(engine)
    return created_tables

def summarize_sql_tables(engine, session):
    inspector = sa.inspect(engine)
    for table_name in inspector.get_table_names():
        rprint(f"[cyan]Summary for table {table_name}:[/cyan]")

        # Print row count
        table = Table(table_name, MetaData(), autoload_with=engine)
        stmt = sa.select(sa.func.count()).select_from(table)
        row_count = session.execute(stmt).scalar_one()
        rprint(f"  - Rows: {row_count}")

        # Print column names and types
        columns = inspector.get_columns(table_name)
        for column in columns:
            rprint(f"  - {column['name']} ({column['type']})")
