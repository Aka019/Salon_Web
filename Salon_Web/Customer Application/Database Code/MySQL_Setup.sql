-- MySQL DDL for CustomerBookings and SalonStaffConfig
-- Run this in your MySQL client to create the database and tables

-- Create database if it doesn't exist
CREATE DATABASE IF NOT EXISTS PTH_Salon;
USE PTH_Salon;

-- ========================
-- Table: CustomerBookings
-- ========================
CREATE TABLE IF NOT EXISTS CustomerBookings (
    BookingID INT AUTO_INCREMENT PRIMARY KEY,
    FullName VARCHAR(100) NOT NULL,
    PhoneNumber VARCHAR(15) NOT NULL,
    BookingDate DATE NOT NULL,
    BookingTime TIME NOT NULL,
    ConfirmationNumber VARCHAR(40) NOT NULL,
    CreatedAt DATETIME DEFAULT CURRENT_TIMESTAMP,
    Service_Type VARCHAR(100) NOT NULL,
    Status VARCHAR(100) NOT NULL DEFAULT 'Booked',
    Location VARCHAR(100) NOT NULL DEFAULT 'Moonlight Hair Salon',
    UNIQUE KEY UQ_CustomerBookings_Confirmation (ConfirmationNumber)
);

-- ========================
-- Table: SalonStaffConfig
-- ========================
CREATE TABLE IF NOT EXISTS SalonStaffConfig (
    ConfigID INT AUTO_INCREMENT PRIMARY KEY,
    ServiceGroup VARCHAR(100) NOT NULL,
    ResourceCount INT NOT NULL DEFAULT 1,
    UpdatedAt DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY UQ_SalonStaffConfig_ServiceGroup (ServiceGroup)
);

-- Insert default service groups if missing
INSERT INTO SalonStaffConfig (ServiceGroup, ResourceCount) VALUES ('Men''s Haircut Barbers', 3)
ON DUPLICATE KEY UPDATE ResourceCount = 3;

INSERT INTO SalonStaffConfig (ServiceGroup, ResourceCount) VALUES ('Women''s Services Staff', 4)
ON DUPLICATE KEY UPDATE ResourceCount = 4;

-- Verify tables
SELECT 'CustomerBookings table status:' AS status;
SELECT COUNT(*) as record_count FROM CustomerBookings;

SELECT 'SalonStaffConfig table status:' AS status;
SELECT * FROM SalonStaffConfig;
