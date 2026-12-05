from database.connection import DatabaseConnection


def createTables():
    """Creates every table (only if it does not exist yet). Called when app.py starts."""
    try:
        db_config = DatabaseConnection()
        cursor = db_config.cursor()

        users_table = """
        CREATE TABLE IF NOT EXISTS users(
            user_id BIGINT AUTO_INCREMENT PRIMARY KEY,
            username VARCHAR(50) NOT NULL UNIQUE,
            hash_password VARCHAR(255) NOT NULL,
            role ENUM('FARMER','BUYER') NOT NULL,
            phone VARCHAR(15) NOT NULL UNIQUE,
            is_active BOOLEAN DEFAULT TRUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );"""

        farmers_table = """
        CREATE TABLE IF NOT EXISTS farmers(
            farmer_id BIGINT AUTO_INCREMENT PRIMARY KEY,
            user_id BIGINT NOT NULL UNIQUE,
            farmer_code VARCHAR(20) NOT NULL UNIQUE,
            full_name VARCHAR(100) NOT NULL,
            address VARCHAR(255),
            experience_years INT DEFAULT 0,
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        );"""

        buyers_table = """
        CREATE TABLE IF NOT EXISTS buyers(
            buyer_id BIGINT AUTO_INCREMENT PRIMARY KEY,
            user_id BIGINT NOT NULL UNIQUE,
            buyer_code VARCHAR(20) NOT NULL UNIQUE,
            full_name VARCHAR(100) NOT NULL,
            address VARCHAR(255),
            experience_years INT DEFAULT 0,
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        );"""

        farms_table = """
        CREATE TABLE IF NOT EXISTS farms(
            farm_id BIGINT AUTO_INCREMENT PRIMARY KEY,
            farmer_id BIGINT NOT NULL,
            farm_name VARCHAR(100),
            address VARCHAR(255),
            latitude DECIMAL(10,7),
            longitude DECIMAL(10,7),
            FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id)
        );"""

        harvests_table = """
        CREATE TABLE IF NOT EXISTS harvests(
            harvest_id BIGINT AUTO_INCREMENT PRIMARY KEY,
            farmer_id BIGINT NOT NULL,
            harvest_date DATE NOT NULL,
            quantity_kg DECIMAL(10,2) NOT NULL,
            quality_grade ENUM('A','B','C') NOT NULL,
            notes VARCHAR(255),
            FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id)
        );"""

        prices_table = """
        CREATE TABLE IF NOT EXISTS cashew_prices(
            price_id BIGINT AUTO_INCREMENT PRIMARY KEY,
            price_date DATE NOT NULL,
            quality_grade ENUM('A','B','C') NOT NULL,
            price_per_kg DECIMAL(10,2) NOT NULL,
            price_per_ton DECIMAL(12,2) NOT NULL,
            UNIQUE(price_date, quality_grade)
        );"""

        weather_table = """
        CREATE TABLE IF NOT EXISTS weather(
            weather_id BIGINT AUTO_INCREMENT PRIMARY KEY,
            location VARCHAR(100) NOT NULL,
            weather_date DATE NOT NULL,
            temperature_c DECIMAL(5,2),
            humidity_percent DECIMAL(5,2),
            rainfall_mm DECIMAL(8,2),
            condition_text VARCHAR(100)
        );"""

        buyer_ratings_table = """
        CREATE TABLE IF NOT EXISTS buyer_ratings(
            rating_id BIGINT AUTO_INCREMENT PRIMARY KEY,
            buyer_id BIGINT NOT NULL,
            farmer_id BIGINT NOT NULL,
            rating INT NOT NULL,
            review VARCHAR(500),
            rating_date DATE NOT NULL,
            CHECK (rating BETWEEN 1 AND 5),
            FOREIGN KEY (buyer_id) REFERENCES buyers(buyer_id),
            FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id)
        );"""

        farmer_ratings_table = """
        CREATE TABLE IF NOT EXISTS farmer_ratings(
            rating_id BIGINT AUTO_INCREMENT PRIMARY KEY,
            farmer_id BIGINT NOT NULL,
            buyer_id BIGINT NOT NULL,
            rating INT NOT NULL,
            review VARCHAR(500),
            rating_date DATE NOT NULL,
            CHECK (rating BETWEEN 1 AND 5),
            FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id),
            FOREIGN KEY (buyer_id) REFERENCES buyers(buyer_id)
        );"""

        connections_table = """
        CREATE TABLE IF NOT EXISTS farmer_connections(
            connection_id BIGINT AUTO_INCREMENT PRIMARY KEY,
            farmer_id BIGINT NOT NULL,
            connected_farmer_id BIGINT NOT NULL,
            status ENUM('PENDING','ACCEPTED','REJECTED') DEFAULT 'PENDING',
            requested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(farmer_id, connected_farmer_id),
            FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id),
            FOREIGN KEY (connected_farmer_id) REFERENCES farmers(farmer_id)
        );"""

        equipment_table = """
        CREATE TABLE IF NOT EXISTS equipment(
            equipment_id BIGINT AUTO_INCREMENT PRIMARY KEY,
            farmer_id BIGINT NOT NULL,
            equipment_name VARCHAR(100) NOT NULL,
            description VARCHAR(255),
            location VARCHAR(100),
            availability_status ENUM('AVAILABLE','UNAVAILABLE') DEFAULT 'AVAILABLE',
            FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id)
        );"""

        equipment_requests_table = """
        CREATE TABLE IF NOT EXISTS equipment_requests(
            request_id BIGINT AUTO_INCREMENT PRIMARY KEY,
            equipment_id BIGINT NOT NULL,
            requester_farmer_id BIGINT NOT NULL,
            request_date DATE NOT NULL,
            status ENUM('PENDING','APPROVED','REJECTED','RETURNED') DEFAULT 'PENDING',
            FOREIGN KEY (equipment_id) REFERENCES equipment(equipment_id),
            FOREIGN KEY (requester_farmer_id) REFERENCES farmers(farmer_id)
        );"""

        contacts_table = """
        CREATE TABLE IF NOT EXISTS contact_requests(
            contact_id BIGINT AUTO_INCREMENT PRIMARY KEY,
            sender_user_id BIGINT NOT NULL,
            receiver_user_id BIGINT NOT NULL,
            message VARCHAR(500),
            status ENUM('PENDING','ACCEPTED','REJECTED') DEFAULT 'PENDING',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (sender_user_id) REFERENCES users(user_id),
            FOREIGN KEY (receiver_user_id) REFERENCES users(user_id)
        );"""

        # order matters: a table must exist before another table points at it
        tables = [
            users_table, farmers_table, buyers_table, farms_table, harvests_table,
            prices_table, weather_table, buyer_ratings_table, farmer_ratings_table,
            connections_table, equipment_table, equipment_requests_table, contacts_table,
        ]
        for table_query in tables:
            cursor.execute(table_query)
        db_config.commit()
        cursor.close()
        db_config.close()
        return "Tables Created"
    except Exception as e:
        return f"Something wrong in database/tables.py : {e}"
