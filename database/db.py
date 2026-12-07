"""MySQL connection pool + a small query() helper used everywhere."""
import os
from dotenv import load_dotenv
from mysql.connector import pooling

load_dotenv()

_pool = pooling.MySQLConnectionPool(
    pool_name="agricashew_pool",
    pool_size=5,
    host=os.getenv("MYSQL_HOST", "localhost"),
    user=os.getenv("MYSQL_USER", "root"),
    password=os.getenv("MYSQL_PASSWORD", ""),
    database=os.getenv("MYSQL_DATABASE", "agricashew"),
)


def query(sql, params=None, fetchone=False, commit=False):
    """Run a query.
    SELECT -> list of dict rows (or one row if fetchone=True)
    INSERT/UPDATE/DELETE -> pass commit=True, returns the new row id."""
    conn = _pool.get_connection()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute(sql, params or ())
        if commit:
            conn.commit()
            return cur.lastrowid
        rows = cur.fetchall()
        return (rows[0] if rows else None) if fetchone else rows
    finally:
        cur.close()
        conn.close()
