#!/bin/sh
# Runs once, when the database is first created. Migrations and application use different
# roles: only the owner changes the schema, and the application cannot bypass row security.
set -eu

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres \
  -v owner_password="$DB_OWNER_PASSWORD" -v app_password="$DB_APP_PASSWORD" \
  -v database="$DB_NAME" <<'SQL'
CREATE ROLE app_owner LOGIN NOSUPERUSER NOBYPASSRLS PASSWORD :'owner_password';
CREATE ROLE app_user LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE PASSWORD :'app_password';
CREATE DATABASE :"database" OWNER app_owner;
SQL

# Only development needs this: the test suite creates and drops its own database.
if [ "${ALLOW_TEST_DATABASE:-false}" = "true" ]; then
  psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres \
    -c "ALTER ROLE app_owner CREATEDB"
fi
