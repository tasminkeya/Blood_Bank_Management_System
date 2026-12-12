CREATE DATABASE IF NOT EXISTS bloodbank
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE bloodbank;

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    username VARCHAR(60) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('admin','staff','donor','recipient') NOT NULL DEFAULT 'donor',
    active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS donors (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NULL,
    name VARCHAR(120) NOT NULL,
    age INT NOT NULL,
    gender VARCHAR(20) NOT NULL,
    blood_group ENUM('A+','A-','B+','B-','O+','O-','AB+','AB-') NOT NULL,
    contact VARCHAR(30) NOT NULL,
    address VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_donor_user FOREIGN KEY (user_id) REFERENCES users(id)
      ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS inventory (
    blood_group ENUM('A+','A-','B+','B-','O+','O-','AB+','AB-') PRIMARY KEY,
    units INT NOT NULL DEFAULT 0 CHECK (units >= 0)
);

CREATE TABLE IF NOT EXISTS donations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    donor_id INT NOT NULL,
    donation_date DATE NOT NULL,
    units INT NOT NULL,
    CONSTRAINT fk_donation_donor FOREIGN KEY (donor_id) REFERENCES donors(id)
);

CREATE TABLE IF NOT EXISTS blood_requests (
    id INT AUTO_INCREMENT PRIMARY KEY,
    requester_name VARCHAR(120) NOT NULL,
    requester_user_id INT NULL,
    blood_group ENUM('A+','A-','B+','B-','O+','O-','AB+','AB-') NOT NULL,
    units INT NOT NULL,
    request_date DATE NOT NULL,
    status ENUM('Pending','Approved','Rejected','Issued') NOT NULL DEFAULT 'Pending',
    CONSTRAINT fk_request_user FOREIGN KEY (requester_user_id) REFERENCES users(id)
      ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS issues (
    id INT AUTO_INCREMENT PRIMARY KEY,
    request_id INT NOT NULL,
    issue_date DATE NOT NULL,
    CONSTRAINT fk_issue_request FOREIGN KEY (request_id) REFERENCES blood_requests(id)
);

INSERT IGNORE INTO inventory (blood_group, units) VALUES
('A+',12),('A-',3),('B+',10),('B-',2),
('O+',15),('O-',4),('AB+',5),('AB-',1);
