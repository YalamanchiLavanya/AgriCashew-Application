-- AgriCashew database schema (MySQL 8+)
-- Run:  mysql -u root -p < schema.sql
CREATE DATABASE IF NOT EXISTS agricashew;
USE agricashew;

CREATE TABLE IF NOT EXISTS users (
    user_id INT PRIMARY KEY AUTO_INCREMENT,
    role ENUM('FARMER','BUYER') NOT NULL,
    username VARCHAR(50) UNIQUE NOT NULL,
    password VARCHAR(255) NOT NULL,          -- bcrypt hash, never plaintext
    phone VARCHAR(15) UNIQUE NOT NULL,
    email VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS farmers (
    farmer_id INT PRIMARY KEY AUTO_INCREMENT,
    user_id INT UNIQUE NOT NULL,
    farmer_code VARCHAR(20) UNIQUE NOT NULL,
    full_name VARCHAR(100) NOT NULL,
    address VARCHAR(255),
    experience_years INT,
    FOREIGN KEY (user_id) REFERENCES users(user_id)
);

CREATE TABLE IF NOT EXISTS buyers (
    buyer_id INT PRIMARY KEY AUTO_INCREMENT,
    user_id INT UNIQUE NOT NULL,
    buyer_code VARCHAR(20) UNIQUE NOT NULL,
    full_name VARCHAR(100) NOT NULL,
    address VARCHAR(255),
    experience_years INT,
    FOREIGN KEY (user_id) REFERENCES users(user_id)
);

CREATE TABLE IF NOT EXISTS farms (
    farm_id INT PRIMARY KEY AUTO_INCREMENT,
    farmer_id INT NOT NULL,
    farm_name VARCHAR(100),
    address VARCHAR(255),
    latitude DECIMAL(10,7),
    longitude DECIMAL(10,7),
    FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id)
);

CREATE TABLE IF NOT EXISTS harvests (
    harvest_id INT PRIMARY KEY AUTO_INCREMENT,
    farmer_id INT NOT NULL,
    harvest_date DATE NOT NULL,
    quantity_kg DECIMAL(10,2) NOT NULL,
    quality_grade ENUM('A','B','C') NOT NULL,
    notes VARCHAR(255),
    FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id)
);

CREATE TABLE IF NOT EXISTS cashew_prices (
    price_id INT PRIMARY KEY AUTO_INCREMENT,
    price_date DATE NOT NULL,
    quality_grade ENUM('A','B','C') NOT NULL,
    price_per_kg DECIMAL(10,2) NOT NULL,
    price_per_ton DECIMAL(12,2) NOT NULL,
    UNIQUE(price_date, quality_grade)
);

CREATE TABLE IF NOT EXISTS weather (
    weather_id INT PRIMARY KEY AUTO_INCREMENT,
    location VARCHAR(100) NOT NULL,
    weather_date DATE NOT NULL,
    temperature_c DECIMAL(5,2),
    humidity_percent DECIMAL(5,2),
    rainfall_mm DECIMAL(8,2),
    condition_text VARCHAR(100)
);

CREATE TABLE IF NOT EXISTS buyer_ratings (   -- buyer rates farmer
    rating_id INT PRIMARY KEY AUTO_INCREMENT,
    buyer_id INT NOT NULL,
    farmer_id INT NOT NULL,
    rating INT NOT NULL,
    review VARCHAR(500),
    rating_date DATE NOT NULL,
    CHECK (rating BETWEEN 1 AND 5),
    FOREIGN KEY (buyer_id) REFERENCES buyers(buyer_id),
    FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id)
);

CREATE TABLE IF NOT EXISTS farmer_ratings (  -- farmer rates buyer
    rating_id INT PRIMARY KEY AUTO_INCREMENT,
    farmer_id INT NOT NULL,
    buyer_id INT NOT NULL,
    rating INT NOT NULL,
    review VARCHAR(500),
    rating_date DATE NOT NULL,
    CHECK (rating BETWEEN 1 AND 5),
    FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id),
    FOREIGN KEY (buyer_id) REFERENCES buyers(buyer_id)
);

CREATE TABLE IF NOT EXISTS farmer_connections (
    connection_id INT PRIMARY KEY AUTO_INCREMENT,
    farmer_id INT NOT NULL,
    connected_farmer_id INT NOT NULL,
    status ENUM('PENDING','ACCEPTED','REJECTED') DEFAULT 'PENDING',
    requested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(farmer_id, connected_farmer_id),
    FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id),
    FOREIGN KEY (connected_farmer_id) REFERENCES farmers(farmer_id)
);

CREATE TABLE IF NOT EXISTS equipment (
    equipment_id INT PRIMARY KEY AUTO_INCREMENT,
    farmer_id INT NOT NULL,
    equipment_name VARCHAR(100) NOT NULL,
    description VARCHAR(255),
    location VARCHAR(100),
    availability_status ENUM('AVAILABLE','UNAVAILABLE') DEFAULT 'AVAILABLE',
    FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id)
);

CREATE TABLE IF NOT EXISTS equipment_requests (
    request_id INT PRIMARY KEY AUTO_INCREMENT,
    equipment_id INT NOT NULL,
    requester_farmer_id INT NOT NULL,
    request_date DATE NOT NULL,
    start_date DATE,
    end_date DATE,
    status ENUM('PENDING','APPROVED','REJECTED','RETURNED') DEFAULT 'PENDING',
    FOREIGN KEY (equipment_id) REFERENCES equipment(equipment_id),
    FOREIGN KEY (requester_farmer_id) REFERENCES farmers(farmer_id)
);

CREATE TABLE IF NOT EXISTS contact_requests (
    contact_id INT PRIMARY KEY AUTO_INCREMENT,
    sender_user_id INT NOT NULL,
    receiver_user_id INT NOT NULL,
    message VARCHAR(500),
    status ENUM('PENDING','ACCEPTED','REJECTED') DEFAULT 'PENDING',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (sender_user_id) REFERENCES users(user_id),
    FOREIGN KEY (receiver_user_id) REFERENCES users(user_id)
);
