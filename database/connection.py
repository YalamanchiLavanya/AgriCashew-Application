import os
import mysql.connector
from dotenv import load_dotenv

load_dotenv()   # reads the .env file, so scripts like seed.py work without app.py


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
    """Run one SQL statement - every query class below uses this.

    SELECT                 -> list of dict rows  (or ONE dict / None when one=True)
    INSERT/UPDATE/DELETE   -> pass commit=True, returns the new row id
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
