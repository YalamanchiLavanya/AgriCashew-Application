"""THE schema of AgriCashew (there is no other copy - schema.sql was removed).

createTables() runs every time app.py starts:
  1. CREATE TABLE IF NOT EXISTS  -> a brand-new empty database gets everything.
  2. _upgrade()                  -> an OLDER database gets the newer columns/rules too.
If anything fails it RAISES, so the app refuses to start on a half-built database.

Rules enforced by MySQL itself (so no bug in Python can break them):
  * one PENDING contact request per sender->receiver pair
  * one review per buyer->farmer pair, and one per farmer->buyer pair
  * one PENDING request per borrower per equipment item
  * only ONE approved (active) loan per equipment item
  * one farm-location row per farmer

How the "only one pending / approved" rules work: a generated column holds 1 while the
status matches and NULL otherwise. MySQL lets a UNIQUE index hold many NULLs, so the
index only ever limits the rows that are currently PENDING (or APPROVED).
"""
from database.connection import DatabaseConnection

DEMO = "Demo data"   # the label seed.py puts on sample prices / weather

TABLES = [
    # ---------------------------------------------------------------- accounts
    """CREATE TABLE IF NOT EXISTS users(
        user_id BIGINT AUTO_INCREMENT PRIMARY KEY,
        username VARCHAR(50) NOT NULL UNIQUE,
        hash_password VARCHAR(255) NOT NULL,
        role ENUM('FARMER','BUYER') NOT NULL,
        phone VARCHAR(15) NOT NULL UNIQUE,
        is_active BOOLEAN DEFAULT TRUE,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )""",
    """CREATE TABLE IF NOT EXISTS farmers(
        farmer_id BIGINT AUTO_INCREMENT PRIMARY KEY,
        user_id BIGINT NOT NULL UNIQUE,
        farmer_code VARCHAR(20) NOT NULL UNIQUE,
        full_name VARCHAR(100) NOT NULL,
        address VARCHAR(255),
        experience_years INT DEFAULT 0,
        profile_image VARCHAR(255) DEFAULT NULL,
        FOREIGN KEY (user_id) REFERENCES users(user_id)
    )""",
   """CREATE TABLE IF NOT EXISTS buyers(
    buyer_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL UNIQUE,
    buyer_code VARCHAR(20) NOT NULL UNIQUE,
    full_name VARCHAR(100) NOT NULL,
    address VARCHAR(255),
    experience_years INT DEFAULT 0,
    profile_image VARCHAR(255) DEFAULT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id)
    )""",
    """CREATE TABLE IF NOT EXISTS farms(
        farm_id BIGINT AUTO_INCREMENT PRIMARY KEY,
        farmer_id BIGINT NOT NULL,
        farm_name VARCHAR(100),
        address VARCHAR(255),
        latitude DECIMAL(10,7),
        longitude DECIMAL(10,7),
        UNIQUE KEY uq_farm_farmer (farmer_id),
        FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id)
    )""",
    # ----------------------------------------------------------------- harvest
    """CREATE TABLE IF NOT EXISTS harvests(
        harvest_id BIGINT AUTO_INCREMENT PRIMARY KEY,
        farmer_id BIGINT NOT NULL,
        harvest_date DATE NOT NULL,
        quantity_kg DECIMAL(10,2) NOT NULL,
        quality_grade ENUM('A','B','C') NOT NULL,
        notes VARCHAR(255),
        FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id)
    )""",
    # ----------------------------------------- market data (always with a source)
    """CREATE TABLE IF NOT EXISTS cashew_prices(
        price_id BIGINT AUTO_INCREMENT PRIMARY KEY,
        price_date DATE NOT NULL,
        quality_grade ENUM('A','B','C') NOT NULL,
        price_per_kg DECIMAL(10,2) NOT NULL,
        price_per_ton DECIMAL(12,2) NOT NULL,
        source VARCHAR(100) NOT NULL DEFAULT 'Manual entry',
        UNIQUE(price_date, quality_grade)
    )""",
    """CREATE TABLE IF NOT EXISTS weather(
        weather_id BIGINT AUTO_INCREMENT PRIMARY KEY,
        location VARCHAR(100) NOT NULL,
        weather_date DATE NOT NULL,
        temperature_c DECIMAL(5,2),
        humidity_percent DECIMAL(5,2),
        rainfall_mm DECIMAL(8,2),
        condition_text VARCHAR(100),
        source VARCHAR(100) NOT NULL DEFAULT 'Saved reading'
    )""",
    # ----------------------------------------------------------------- ratings
    """CREATE TABLE IF NOT EXISTS buyer_ratings(
        rating_id BIGINT AUTO_INCREMENT PRIMARY KEY,
        buyer_id BIGINT NOT NULL,
        farmer_id BIGINT NOT NULL,
        rating INT NOT NULL,
        review VARCHAR(500),
        rating_date DATE NOT NULL,
        CHECK (rating BETWEEN 1 AND 5),
        UNIQUE KEY uq_buyer_rates_farmer (buyer_id, farmer_id),
        FOREIGN KEY (buyer_id) REFERENCES buyers(buyer_id),
        FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id)
    )""",
    """CREATE TABLE IF NOT EXISTS farmer_ratings(
        rating_id BIGINT AUTO_INCREMENT PRIMARY KEY,
        farmer_id BIGINT NOT NULL,
        buyer_id BIGINT NOT NULL,
        rating INT NOT NULL,
        review VARCHAR(500),
        rating_date DATE NOT NULL,
        CHECK (rating BETWEEN 1 AND 5),
        UNIQUE KEY uq_farmer_rates_buyer (farmer_id, buyer_id),
        FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id),
        FOREIGN KEY (buyer_id) REFERENCES buyers(buyer_id)
    )""",
    # ------------------------------------------------- farmer <-> farmer network
    """CREATE TABLE IF NOT EXISTS farmer_connections(
        connection_id BIGINT AUTO_INCREMENT PRIMARY KEY,
        farmer_id BIGINT NOT NULL,
        connected_farmer_id BIGINT NOT NULL,
        status ENUM('PENDING','ACCEPTED','REJECTED') DEFAULT 'PENDING',
        requested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(farmer_id, connected_farmer_id),
        FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id),
        FOREIGN KEY (connected_farmer_id) REFERENCES farmers(farmer_id)
    )""",
    # --------------------------------------------------------- equipment sharing
    """CREATE TABLE IF NOT EXISTS equipment(
        equipment_id BIGINT AUTO_INCREMENT PRIMARY KEY,
        farmer_id BIGINT NOT NULL,
        equipment_name VARCHAR(100) NOT NULL,
        description VARCHAR(255),
        location VARCHAR(100),
        availability_status ENUM('AVAILABLE','UNAVAILABLE') DEFAULT 'AVAILABLE',
        FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id)
    )""",
    """CREATE TABLE IF NOT EXISTS equipment_requests(
        request_id BIGINT AUTO_INCREMENT PRIMARY KEY,
        equipment_id BIGINT NOT NULL,
        requester_farmer_id BIGINT NOT NULL,
        request_date DATE NOT NULL,
        status ENUM('PENDING','APPROVED','REJECTED','RETURNED') DEFAULT 'PENDING',
        pending_key TINYINT GENERATED ALWAYS AS (IF(status = 'PENDING', 1, NULL)) STORED,
        approved_key TINYINT GENERATED ALWAYS AS (IF(status = 'APPROVED', 1, NULL)) STORED,
        UNIQUE KEY uq_equipment_one_pending (equipment_id, requester_farmer_id, pending_key),
        UNIQUE KEY uq_equipment_one_loan (equipment_id, approved_key),
        FOREIGN KEY (equipment_id) REFERENCES equipment(equipment_id),
        FOREIGN KEY (requester_farmer_id) REFERENCES farmers(farmer_id)
    )""",
    # ------------------------------------------------- buyer <-> farmer messages
    """CREATE TABLE IF NOT EXISTS contact_requests(
        contact_id BIGINT AUTO_INCREMENT PRIMARY KEY,
        sender_user_id BIGINT NOT NULL,
        receiver_user_id BIGINT NOT NULL,
        message VARCHAR(500),
        status ENUM('PENDING','ACCEPTED','REJECTED') DEFAULT 'PENDING',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        pending_key TINYINT GENERATED ALWAYS AS (IF(status = 'PENDING', 1, NULL)) STORED,
        UNIQUE KEY uq_contact_one_pending (sender_user_id, receiver_user_id, pending_key),
        FOREIGN KEY (sender_user_id) REFERENCES users(user_id),
        FOREIGN KEY (receiver_user_id) REFERENCES users(user_id)
    )""",
]


# ---------------------------------------------------------------- upgrade helpers
def _has_column(cur, table, column):
    cur.execute("SELECT COUNT(*) FROM information_schema.columns "
                "WHERE table_schema = DATABASE() AND table_name = %s AND column_name = %s",
                (table, column))
    return cur.fetchone()[0] > 0


def _has_index(cur, table, index):
    cur.execute("SELECT COUNT(*) FROM information_schema.statistics "
                "WHERE table_schema = DATABASE() AND table_name = %s AND index_name = %s",
                (table, index))
    return cur.fetchone()[0] > 0


def _upgrade(cur):
        # Add profile image columns to existing databases
    if not _has_column(cur, "farmers", "profile_image"):
        cur.execute(
            "ALTER TABLE farmers ADD COLUMN profile_image VARCHAR(255) DEFAULT NULL"
        )

    if not _has_column(cur, "buyers", "profile_image"):
        cur.execute(
            "ALTER TABLE buyers ADD COLUMN profile_image VARCHAR(255) DEFAULT NULL"
        )
    """Bring a database created by an OLDER version of this project up to date.
    Every step first checks whether it is needed, so on a fresh database it does nothing."""

    # prices / weather: remember where the numbers came from.
    # Before this change the only way to get rows in was seed.py, so old rows ARE demo data.
    for table in ("cashew_prices", "weather"):
        if not _has_column(cur, table, "source"):
            default = "Manual entry" if table == "cashew_prices" else "Saved reading"
            cur.execute(f"ALTER TABLE {table} ADD COLUMN source VARCHAR(100) NOT NULL DEFAULT '{default}'")
            cur.execute(f"UPDATE {table} SET source = %s", (DEMO,))

    # one farm row per farmer (keep the oldest if an old database has duplicates)
    if not _has_index(cur, "farms", "uq_farm_farmer"):
        cur.execute("DELETE f1 FROM farms f1 JOIN farms f2 "
                    "ON f1.farmer_id = f2.farmer_id AND f1.farm_id > f2.farm_id")
        cur.execute("ALTER TABLE farms ADD UNIQUE KEY uq_farm_farmer (farmer_id)")

    # one review per pair (keep the newest review of each pair)
    for table, a, b, index in (("buyer_ratings", "buyer_id", "farmer_id", "uq_buyer_rates_farmer"),
                               ("farmer_ratings", "farmer_id", "buyer_id", "uq_farmer_rates_buyer")):
        if not _has_index(cur, table, index):
            cur.execute(f"DELETE r1 FROM {table} r1 JOIN {table} r2 "
                        f"ON r1.{a} = r2.{a} AND r1.{b} = r2.{b} AND r1.rating_id < r2.rating_id")
            cur.execute(f"ALTER TABLE {table} ADD UNIQUE KEY {index} ({a}, {b})")

    # contact requests: one pending request per pair (older duplicates become REJECTED)
    if not _has_index(cur, "contact_requests", "uq_contact_one_pending"):
        cur.execute("UPDATE contact_requests c1 JOIN contact_requests c2 "
                    "ON c1.sender_user_id = c2.sender_user_id AND c1.receiver_user_id = c2.receiver_user_id "
                    "AND c1.status = 'PENDING' AND c2.status = 'PENDING' AND c1.contact_id < c2.contact_id "
                    "SET c1.status = 'REJECTED'")
        if not _has_column(cur, "contact_requests", "pending_key"):
            cur.execute("ALTER TABLE contact_requests ADD COLUMN pending_key TINYINT "
                        "GENERATED ALWAYS AS (IF(status = 'PENDING', 1, NULL)) STORED")
        cur.execute("ALTER TABLE contact_requests ADD UNIQUE KEY uq_contact_one_pending "
                    "(sender_user_id, receiver_user_id, pending_key)")

    # equipment requests: one pending per borrower, ONE active loan per item
    if not _has_index(cur, "equipment_requests", "uq_equipment_one_loan"):
        # the old bug allowed several APPROVED rows for one item: keep the newest, close the rest
        cur.execute("UPDATE equipment_requests r1 JOIN equipment_requests r2 "
                    "ON r1.equipment_id = r2.equipment_id AND r1.status = 'APPROVED' "
                    "AND r2.status = 'APPROVED' AND r1.request_id < r2.request_id "
                    "SET r1.status = 'RETURNED'")
        cur.execute("UPDATE equipment_requests r1 JOIN equipment_requests r2 "
                    "ON r1.equipment_id = r2.equipment_id AND r1.requester_farmer_id = r2.requester_farmer_id "
                    "AND r1.status = 'PENDING' AND r2.status = 'PENDING' AND r1.request_id < r2.request_id "
                    "SET r1.status = 'REJECTED'")
        if not _has_column(cur, "equipment_requests", "pending_key"):
            cur.execute("ALTER TABLE equipment_requests ADD COLUMN pending_key TINYINT "
                        "GENERATED ALWAYS AS (IF(status = 'PENDING', 1, NULL)) STORED")
        if not _has_column(cur, "equipment_requests", "approved_key"):
            cur.execute("ALTER TABLE equipment_requests ADD COLUMN approved_key TINYINT "
                        "GENERATED ALWAYS AS (IF(status = 'APPROVED', 1, NULL)) STORED")
        if not _has_index(cur, "equipment_requests", "uq_equipment_one_pending"):
            cur.execute("ALTER TABLE equipment_requests ADD UNIQUE KEY uq_equipment_one_pending "
                        "(equipment_id, requester_farmer_id, pending_key)")
        cur.execute("ALTER TABLE equipment_requests ADD UNIQUE KEY uq_equipment_one_loan "
                    "(equipment_id, approved_key)")
        # an item is UNAVAILABLE exactly while someone has it on loan
        cur.execute("UPDATE equipment e SET availability_status = IF(EXISTS("
                    "SELECT 1 FROM equipment_requests r "
                    "WHERE r.equipment_id = e.equipment_id AND r.status = 'APPROVED'), "
                    "'UNAVAILABLE', 'AVAILABLE')")


def createTables():
    """Create every table, upgrade older ones. RAISES RuntimeError on any failure."""
    connection = None
    try:
        connection = DatabaseConnection()
        cursor = connection.cursor()
        for statement in TABLES:          # order matters: a table must exist before another points at it
            cursor.execute(statement)
        _upgrade(cursor)
        connection.commit()
        cursor.close()
        return "Tables ready"
    except Exception as e:
        raise RuntimeError(f"Could not set up the database tables (database/tables.py): {e}") from e
    finally:
        if connection is not None:
            connection.close()
