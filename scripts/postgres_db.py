#!/usr/bin/env python

import os
import subprocess

import typer

app = typer.Typer(no_args_is_help=True)

DEFAULT_CONTAINER_NAME = "dwca-db"
DEFAULT_DB_NAME = "dwca"
DEFAULT_HOST_PORT = 5432
DEFAULT_POSTGRES_VERSION = 16
DEFAULT_DB_DATA_PATH = "data/db"


def db_exists(container_name: str):
    try:
        subprocess.run(
            ["docker", "inspect", container_name],
            check=True,
            stdout=subprocess.PIPE,
        )
        return True
    except subprocess.CalledProcessError:
        return False


def database_url(db_name: str, host_port: int):
    return f"postgresql://postgres@localhost:{host_port}/{db_name}"


@app.command()
def start(
    container_name: str = typer.Option(
        DEFAULT_CONTAINER_NAME, help="Name of the Docker container"
    ),
    db_name: str = typer.Option(
        DEFAULT_DB_NAME, help="Name of the PostgreSQL database"
    ),
    host_port: int = typer.Option(
        DEFAULT_HOST_PORT, help="Host port to bind to PostgreSQL container"
    ),
    postgres_version: str = typer.Option(
        str(DEFAULT_POSTGRES_VERSION), help="Version of PostgreSQL to use"
    ),
    db_data_path: str = typer.Option(
        DEFAULT_DB_DATA_PATH, help="Path to store PostgreSQL data"
    ),
):
    current_dir = os.getcwd()
    db_data_path = os.path.join(current_dir, db_data_path)

    if db_exists(container_name):
        typer.echo(f"Database '{container_name}' already exists.", err=True)
        subprocess.run(
            ["docker", "start", container_name],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.STDOUT,
        )
    else:
        # Run the docker container
        subprocess.run(
            [
                "docker",
                "run",
                "-d",
                "-i",
                "--name",
                container_name,
                "-v",
                f"{db_data_path}:/var/lib/postgresql/data",
                "-p",
                f"{host_port}:5432",
                "-e",
                "POSTGRES_HOST_AUTH_METHOD=trust",
                "-e",
                f"POSTGRES_DB={db_name}",
                f"postgres:{postgres_version}",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.STDOUT,
        )

        # Get the docker logs
        subprocess.run(
            ["docker", "logs", container_name, "--tail", "100"],
            check=True,
            stderr=subprocess.STDOUT,
        )

    connection_string = database_url(db_name, host_port)

    # Informational messages using typer's console echo
    typer.echo(
        (
            '\nDatabase running. Connection string for "--db-url" parameter:'
            f' "{connection_string}"\n'
        ),
        err=True,
    )

    # Return the connection string
    print(connection_string)


@app.command()
def stop(
    container_name: str = typer.Option(
        DEFAULT_CONTAINER_NAME, help="Name of the Docker container"
    )
):
    try:
        # Stop and remove the docker container
        subprocess.run(["docker", "stop", container_name], check=True)
        typer.echo(f"Container '{container_name}' stopped.", err=True)
    except subprocess.CalledProcessError as e:
        typer.echo(f"An error occurred: {e}", err=True)
        raise


@app.command()
def delete(
    container_name: str = typer.Option(
        DEFAULT_CONTAINER_NAME, help="Name of the Docker container"
    )
):
    try:
        # Stop and remove the docker container
        subprocess.run(["docker", "stop", container_name], check=True)
        subprocess.run(["docker", "rm", container_name], check=True)
        typer.echo(f"Container '{container_name}' stopped and removed.", err=True)
    except subprocess.CalledProcessError as e:
        typer.echo(f"An error occurred: {e}", err=True)
        raise


if __name__ == "__main__":
    app()
