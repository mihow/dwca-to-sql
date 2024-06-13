import typer

from .convert import app as convert_app
from .summarize import app as summarize_app

app = typer.Typer(no_args_is_help=True)


app.add_typer(summarize_app, name="summarize")
app.add_typer(convert_app, name="convert")

if __name__ == "__main__":
    app()
