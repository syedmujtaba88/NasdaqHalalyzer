# PostgreSQL Database Setup Guide for NasdaqHalalyzer

## Prerequisites
- PostgreSQL installed on Ubuntu server
- Access to postgres superuser account

## Setup Instructions

### Step 1: Update the password in the SQL script
Before running the script, edit `setup_database.sql` and replace `'your_secure_password_here'` with a strong password for the NasdaqHalalyzer user.

### Step 2: Execute the setup script
Run the following command as the postgres user:

```bash
sudo -u postgres psql -f setup_database.sql
```

### Step 3: Verify the setup
Connect to the new database to verify everything was created correctly:

```bash
sudo -u postgres psql -d "NasdaqHalalyzer"
```

Then run these verification commands:
```sql
-- Check if user exists
\du "NasdaqHalalyzer"

-- Check if database exists
\l "NasdaqHalalyzer"

-- Check if schema exists
\dn "NasdaqHalalyzer"

-- Check current search_path
SHOW search_path;

-- Test creating a table in the schema
CREATE TABLE test_table (id SERIAL PRIMARY KEY, name VARCHAR(50));
\dt
DROP TABLE test_table;
```

### Step 4: Connect as the new user
Test connecting as the NasdaqHalalyzer user:

```bash
psql -h localhost -U "NasdaqHalalyzer" -d "NasdaqHalalyzer"
```

## What was created:

1. **User**: `NasdaqHalalyzer` with password authentication
2. **Database**: `NasdaqHalalyzer` owned by the NasdaqHalalyzer user
3. **Schema**: `NasdaqHalalyzer` within the database, owned by the NasdaqHalalyzer user

## Privileges granted:

- Full privileges on the database
- Full privileges on the schema
- Full privileges on all current and future tables, sequences, and functions in the schema
- Default search_path set to use the NasdaqHalalyzer schema first

## Security Notes:

- Change the default password to something secure
- Consider setting up SSL connections for production use
- Regularly backup the database
- Monitor user access and permissions

## Connection Information:

- **Host**: localhost (or your server IP)
- **Database**: NasdaqHalalyzer
- **Username**: NasdaqHalalyzer
- **Schema**: NasdaqHalalyzer (set as default)
