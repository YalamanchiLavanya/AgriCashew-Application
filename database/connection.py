import os
from contextlib import contextmanager

import mysql.connector
from dotenv import load_dotenv

load_dotenv()   # reads .env, so scripts like seed.py work without app.py


def DatabaseConnection():
    """Open a new MySQL connection using the values in .env"""
    return mysql.connector.connect(
        host=os.environ["DB_HOST"],
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        database=os.environ["DB_NAME"],
    )


def query(sql, params=(), one=False, commit=False):
    """Run one statement.

    SELECT                -> list of dict rows  (or ONE dict / None when one=True)
    INSERT (commit=True)  -> the new row id
    For UPDATE / DELETE use execute() instead - it tells you whether anything changed.
    Always use %s placeholders for values - never build SQL with f-strings
    (that is what stops SQL injection).
    """
    connection = DatabaseConnection()
    cursor = connection.cursor(dictionary=True, buffered=True)
    try:
        cursor.execute(sql, params)
        if commit:
            connection.commit()
            return cursor.lastrowid
        rows = cursor.fetchall()
        if one:
            return rows[0] if rows else None
        return rows
    finally:
        cursor.close()
        connection.close()


def execute(sql, params=()):
    """Run an UPDATE / DELETE / INSERT and return the number of rows it changed.

    0 means nothing happened (wrong id, not allowed, already done...), so the
    route can tell the user the truth instead of always saying "Success".
    """
    connection = DatabaseConnection()
    cursor = connection.cursor()
    try:
        cursor.execute(sql, params)
        connection.commit()
        return cursor.rowcount
    finally:
        cursor.close()
        connection.close()


@contextmanager
def transaction():
    """All-or-nothing group of statements:

        with transaction() as cur:
            cur.execute(...)
            cur.execute(...)

    Leaving the block normally commits; an exception rolls EVERYTHING back.
    Use  SELECT ... FOR UPDATE  inside it to lock rows other users might change.
    """
    connection = DatabaseConnection()
    cursor = connection.cursor(dictionary=True, buffered=True)
    try:
        yield cursor
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        cursor.close()
        connection.close()
