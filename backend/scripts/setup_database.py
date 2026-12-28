"""Create resolveiq_db and save the settings in backend/.env.

Run from the backend folder:
    .venv\\Scripts\\python scripts\\setup_database.py

The password is typed in hidden mode. It is stored only in backend/.env,
which .gitignore keeps out of Git.
"""

import getpass
import secrets
import sys
from pathlib import Path

from dotenv import dotenv_values, set_key
from sqlalchemy import URL, create_engine, text
from sqlalchemy.exc import OperationalError

HOST = "localhost"
PORT = 3306
USER = "root"
DB_NAME = "resolveiq_db"
ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


def build_url(password: str, database: str | None = None) -> URL:
    """URL.create safely handles special characters such as @ or # in the password."""
    return URL.create(
        "mysql+pymysql",
        username=USER,
        password=password,
        host=HOST,
        port=PORT,
        database=database,
        query={"charset": "utf8mb4"},
    )


def secure_fresh_install(password: str) -> None:
    """setup_mysql.bat leaves root without a password. If that is still so, set one now."""
    engine = create_engine(build_url(""))
    try:
        with engine.connect() as conn:
            conn.exec_driver_sql("ALTER USER 'root'@'localhost' IDENTIFIED BY %s", (password,))
            print("Set the password for the MySQL root user.")
    except OperationalError as error:
        if error.orig.args[0] != 1045:  # 1045 means a password already exists, which is good
            raise
    finally:
        engine.dispose()


def create_database(password: str) -> None:
    # Connect without a database name, because it may not exist yet.
    engine = create_engine(build_url(password))
    try:
        with engine.connect() as conn:
            version = conn.execute(text("SELECT VERSION()")).scalar_one()
            if "mariadb" in version.lower() or int(version.split(".")[0]) < 8:
                sys.exit(f"ERROR: MySQL 8.0 or newer is required, but found {version}.")
            conn.execute(
                text(
                    f"CREATE DATABASE IF NOT EXISTS {DB_NAME} "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci"
                )
            )
    finally:
        engine.dispose()


def verify(password: str) -> None:
    """Reconnect using the new database and print what the server reports."""
    engine = create_engine(build_url(password, DB_NAME))
    try:
        with engine.connect() as conn:
            row = conn.execute(
                text(
                    "SELECT VERSION() AS version, DATABASE() AS db, "
                    "@@character_set_database AS charset, "
                    "@@default_storage_engine AS engine"
                )
            ).one()
    finally:
        engine.dispose()
    print(f"  MySQL version : {row.version}")
    print(f"  Database      : {row.db}")
    print(f"  Character set : {row.charset}")
    print(f"  Engine        : {row.engine}")


def save_env(password: str, env_file: Path = ENV_FILE) -> None:
    """Write DATABASE_URL and JWT_SECRET, and keep any other settings already in the file."""
    url = build_url(password, DB_NAME).render_as_string(hide_password=False)
    set_key(env_file, "DATABASE_URL", url)
    if not dotenv_values(env_file).get("JWT_SECRET"):  # a new secret would sign everyone out
        set_key(env_file, "JWT_SECRET", secrets.token_urlsafe(48))


def explain(error: OperationalError) -> str:
    code = error.orig.args[0] if error.orig and error.orig.args else None
    if code == 2003:
        return (
            f"Cannot reach MySQL on {HOST}:{PORT}. "
            "Start it with start_mysql.bat, then try again."
        )
    if code == 1045:
        return "Wrong password for the MySQL root user. Run the script again."
    return str(error.orig)


def main() -> None:
    password = getpass.getpass(f"MySQL password for '{USER}' (hidden while typing): ")
    if not password:
        sys.exit("ERROR: The password cannot be empty.")
    try:
        secure_fresh_install(password)
        create_database(password)
        print("Connected. Database is ready:")
        verify(password)
    except OperationalError as error:
        sys.exit(f"ERROR: {explain(error)}")
    save_env(password)
    print(f"  Saved         : {ENV_FILE}")
    print("Done. Next: alembic upgrade head")


if __name__ == "__main__":
    main()
