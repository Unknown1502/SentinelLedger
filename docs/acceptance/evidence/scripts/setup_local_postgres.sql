-- One-time administrator step for SentinelLedger on an existing PostgreSQL 17 server.
-- Run it through setup_local_postgres.ps1, which supplies the generated passwords.
-- It creates two roles and two databases and touches nothing else. Safe to run again.
\set ON_ERROR_STOP on
\set VERBOSITY terse
\getenv owner_pw SENTINEL_OWNER_PW
\getenv test_pw SENTINEL_TEST_PW

-- Refuse to start on the wrong server, or where these names already mean something else.
DO $$
BEGIN
    IF current_setting('server_version_num')::int / 10000 <> 17 THEN
        RAISE EXCEPTION 'this server is not PostgreSQL 17; nothing was changed';
    END IF;
    IF NOT (SELECT rolsuper FROM pg_roles WHERE rolname = current_user) THEN
        RAISE EXCEPTION 'connect as the postgres administrator; nothing was changed';
    END IF;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname IN ('sentinel_owner', 'sentinel_test')
               AND coalesce(shobj_description(oid, 'pg_authid'), '') <> 'SentinelLedger local setup') THEN
        RAISE EXCEPTION 'a role named sentinel_owner or sentinel_test already exists and this script did not create it; nothing was changed';
    END IF;
    IF EXISTS (SELECT 1 FROM pg_database
               WHERE (datname = 'sentinelledger' AND pg_get_userbyid(datdba) <> 'sentinel_owner')
                  OR (datname = 'sentinelledger_test' AND pg_get_userbyid(datdba) <> 'sentinel_test')) THEN
        RAISE EXCEPTION 'a sentinelledger database already exists under another owner; nothing was changed';
    END IF;
    -- deploy/provision_db.py creates these later; a role that is already there was made by someone else.
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname IN ('sentinel_app', 'sentinel_app_test'))
       AND NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'sentinelledger') THEN
        RAISE EXCEPTION 'a role named sentinel_app or sentinel_app_test already exists; nothing was changed';
    END IF;
END $$;

-- Names and attributes only, so that "nothing else changed" can be checked afterwards.
\pset format unaligned
\pset tuples_only on
\set snapshot 'SELECT ''database'', datname, pg_get_userbyid(datdba), coalesce(datacl::text, ''default'') FROM pg_database UNION ALL SELECT ''role'', rolname, concat_ws('','', CASE WHEN rolsuper THEN ''superuser'' END, CASE WHEN rolcreatedb THEN ''createdb'' END, CASE WHEN rolcreaterole THEN ''createrole'' END, CASE WHEN rolreplication THEN ''replication'' END, CASE WHEN rolbypassrls THEN ''bypassrls'' END, CASE WHEN rolcanlogin THEN ''login'' END), '''' FROM pg_roles WHERE rolname !~ ''^pg_'' ORDER BY 1, 2'
\o before.txt
:snapshot;
\o

-- Keep the new passwords out of the server log, including when a statement fails.
SET log_statement = 'none';
SET log_min_error_statement = 'panic';
SET password_encryption = 'scram-sha-256';

-- Owner of the application database. Not a superuser; CREATEROLE lets deploy/provision_db.py
-- create the restricted role the service runs as.
SELECT 'CREATE ROLE sentinel_owner' WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'sentinel_owner') \gexec
COMMENT ON ROLE sentinel_owner IS 'SentinelLedger local setup';
ALTER ROLE sentinel_owner LOGIN NOSUPERUSER NOCREATEDB CREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD :'owner_pw';

-- Test suite only. It creates and removes its own roles and databases, and switches triggers off
-- inside its own test database to simulate a tampering administrator.
SELECT 'CREATE ROLE sentinel_test' WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'sentinel_test') \gexec
COMMENT ON ROLE sentinel_test IS 'SentinelLedger local setup';
ALTER ROLE sentinel_test LOGIN NOSUPERUSER CREATEDB CREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD :'test_pw';
ALTER ROLE sentinel_test SET createrole_self_grant = 'set, inherit';
GRANT SET ON PARAMETER session_replication_role TO sentinel_test;

SELECT 'CREATE DATABASE sentinelledger OWNER sentinel_owner'
    WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'sentinelledger') \gexec
SELECT 'CREATE DATABASE sentinelledger_test OWNER sentinel_test'
    WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'sentinelledger_test') \gexec
REVOKE ALL ON DATABASE sentinelledger FROM PUBLIC;

\o after.txt
:snapshot;
\o
\echo 'database setup finished'
