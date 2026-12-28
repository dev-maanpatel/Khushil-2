-- ResolveIQ, Phase 1: create the database.
-- setup_database.py runs the same CREATE DATABASE statement for you.
-- You can also run this file in MySQL Workbench (lightning icon). It is safe to run again.

-- utf8mb4 stores every Unicode character: English, Hindi, Gujarati and emoji.
-- 0900_ai_ci is the MySQL 8 sorting rule: accent-insensitive, case-insensitive.
CREATE DATABASE IF NOT EXISTS resolveiq_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_0900_ai_ci;

USE resolveiq_db;

-- Check 1: server version (must be 8.0 or newer) and the selected database.
SELECT VERSION() AS mysql_version, DATABASE() AS current_database;

-- Check 2: character set and collation of our database.
SELECT schema_name, default_character_set_name, default_collation_name
FROM information_schema.schemata
WHERE schema_name = 'resolveiq_db';

-- Check 3: InnoDB must be the default engine (it gives us transactions and foreign keys).
SELECT engine, support, transactions
FROM information_schema.engines
WHERE engine = 'InnoDB';
