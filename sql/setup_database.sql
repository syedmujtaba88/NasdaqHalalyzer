-- PostgreSQL Database Setup Script for NasdaqHalalyzer
-- This script creates database, schema, and user with proper privileges

-- Connect to PostgreSQL as superuser (postgres) to create database and user
-- Run: sudo -u postgres psql -f setup_database.sql

-- Create the user first
CREATE USER "NasdaqHalalyzer" WITH PASSWORD 'NasdaqHalalyzer!23';

-- Create the database
CREATE DATABASE "NasdaqHalalyzer" OWNER "NasdaqHalalyzer";

-- Grant all privileges on the database to the user
GRANT ALL PRIVILEGES ON DATABASE "NasdaqHalalyzer" TO "NasdaqHalalyzer";

-- Connect to the new database to create schema
\c "NasdaqHalalyzer"

-- Create the schema
CREATE SCHEMA IF NOT EXISTS "NasdaqHalalyzer" AUTHORIZATION "NasdaqHalalyzer";

-- Grant all privileges on the schema to the user
GRANT ALL ON SCHEMA "NasdaqHalalyzer" TO "NasdaqHalalyzer";

-- Grant all privileges on all tables in schema (existing and future)
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA "NasdaqHalalyzer" TO "NasdaqHalalyzer";
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA "NasdaqHalalyzer" TO "NasdaqHalalyzer";
GRANT ALL PRIVILEGES ON ALL FUNCTIONS IN SCHEMA "NasdaqHalalyzer" TO "NasdaqHalalyzer";

-- Set default privileges for future objects
ALTER DEFAULT PRIVILEGES IN SCHEMA "NasdaqHalalyzer" GRANT ALL ON TABLES TO "NasdaqHalalyzer";
ALTER DEFAULT PRIVILEGES IN SCHEMA "NasdaqHalalyzer" GRANT ALL ON SEQUENCES TO "NasdaqHalalyzer";
ALTER DEFAULT PRIVILEGES IN SCHEMA "NasdaqHalalyzer" GRANT ALL ON FUNCTIONS TO "NasdaqHalalyzer";

-- Set the default schema for the user
ALTER USER "NasdaqHalalyzer" SET search_path = "NasdaqHalalyzer", public;

-- Display confirmation
\echo 'Database, schema, and user "NasdaqHalalyzer" created successfully!'
\echo 'User has full privileges on database and schema.'
\echo 'Default search_path set to use NasdaqHalalyzer schema first.'
