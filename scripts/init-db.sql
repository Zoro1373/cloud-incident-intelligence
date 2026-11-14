-- ==============================================================================
-- Initialization script for PostgreSQL 16 (Local Development)
-- Prepares database users and roles for Phase 1 schema migrations
-- ==============================================================================

-- Create application user role if it doesn't already exist
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'app_user') THEN
        CREATE ROLE app_user WITH LOGIN PASSWORD 'app_password';
    END IF;
END
$$;

-- Create dedicated audit writer role with restricted capabilities
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'audit_writer') THEN
        CREATE ROLE audit_writer WITH LOGIN PASSWORD 'audit_password';
    END IF;
END
$$;

-- Grant database connection permissions
GRANT CONNECT ON DATABASE incident_db TO app_user;
GRANT CONNECT ON DATABASE incident_db TO audit_writer;

-- Grant schema privileges on public
GRANT USAGE, CREATE ON SCHEMA public TO app_user;
GRANT USAGE ON SCHEMA public TO audit_writer;

-- Note: In Phase 1, specific table-level grants will restrict audit_writer to INSERT-only on audit_records
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO app_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO app_user;

