
import os

from contextlib import contextmanager

from dotenv import load_dotenv
from sqlalchemy.engine import URL

from langgraph.checkpoint.postgres import PostgresSaver


load_dotenv()


def build_checkpoint_connection_string():

    database_url = URL.create(
        drivername="postgresql",
        username=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        host=os.environ["POSTGRES_HOST"],
        port=int(
            os.environ.get("POSTGRES_PORT", "5432")
        ),
        database=os.environ["POSTGRES_DB"]
    )

    return database_url.render_as_string(
        hide_password=False
    )


@contextmanager
def get_checkpoint_saver():

    connection_string = (
        build_checkpoint_connection_string()
    )

    with PostgresSaver.from_conn_string(
        connection_string
    ) as checkpointer:

        yield checkpointer


def initialize_checkpoint_storage():

    with get_checkpoint_saver() as checkpointer:

        checkpointer.setup()

    return True


if __name__ == "__main__":

    initialize_checkpoint_storage()

    print(
        "PostgreSQL checkpoint storage "
        "initialized successfully"
    )
