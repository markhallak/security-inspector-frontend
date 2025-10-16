import os
from typing import Any, Dict

import psycopg
from psycopg import Connection
from psycopg.conninfo import make_conninfo


def getConnectionSettings() -> Dict[str, Any]:
    return {
        "host": os.getenv("POSTGRES_HOST", "localhost"),
        "port": int(os.getenv("POSTGRES_PORT", "5432")),
        "dbname": os.getenv("POSTGRES_DB", "postgres"),
        "user": os.getenv("POSTGRES_USER", "postgres"),
        "password": os.getenv("POSTGRES_PASSWORD", "postgres"),
    }


def getConnectionInfo() -> str:
    return make_conninfo(**getConnectionSettings())


def getConnection() -> Connection:
    return psycopg.connect(**getConnectionSettings(), autocommit=False)


def resetDatabase() -> None:
    with getConnection() as dbConnection:
        with dbConnection.cursor() as dbCursor:
            dbCursor.execute("DROP SCHEMA public CASCADE;")
            dbCursor.execute("CREATE SCHEMA public;")
            dbCursor.execute("GRANT ALL ON SCHEMA public TO CURRENT_USER;")
            dbCursor.execute("GRANT ALL ON SCHEMA public TO public;")
        dbConnection.commit()


def initializeDatabase() -> None:
    schemaSql = """
    CREATE EXTENSION IF NOT EXISTS pgcrypto;

    CREATE TABLE IF NOT EXISTS "user" (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      name text NOT NULL,
      username text NOT NULL UNIQUE,
      password_hash text NOT NULL,
      is_admin boolean NOT NULL DEFAULT false,
      created_at timestamptz NOT NULL DEFAULT now()
    );

    CREATE TABLE IF NOT EXISTS site (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      name text NOT NULL,
      lat double precision,
      lon double precision,
      created_by uuid REFERENCES "user"(id) ON DELETE SET NULL,
      created_at timestamptz NOT NULL DEFAULT now()
    );

    CREATE TABLE IF NOT EXISTS rating_option (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      value text NOT NULL
    );

    CREATE TABLE IF NOT EXISTS site_rating_option (
      site_id uuid NOT NULL REFERENCES site(id) ON DELETE CASCADE,
      rating_option_id uuid NOT NULL REFERENCES rating_option(id) ON DELETE CASCADE,
      PRIMARY KEY (site_id, rating_option_id)
    );

    CREATE TABLE IF NOT EXISTS checkbox_option (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      value text NOT NULL,
      created_at timestamptz NOT NULL DEFAULT now()
    );

    CREATE TABLE IF NOT EXISTS site_checkbox_option (
      site_id uuid NOT NULL REFERENCES site(id) ON DELETE CASCADE,
      checkbox_option_id uuid NOT NULL REFERENCES checkbox_option(id) ON DELETE CASCADE,
      PRIMARY KEY (site_id, checkbox_option_id)
    );

    CREATE TABLE IF NOT EXISTS report (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      site_id uuid NOT NULL REFERENCES site(id) ON DELETE CASCADE,
      sent_by uuid REFERENCES "user"(id) ON DELETE SET NULL,
      submitted_at timestamptz NOT NULL DEFAULT now(),
      submitted_lat double precision,
      submitted_lon double precision
    );

    CREATE TABLE IF NOT EXISTS report_photo (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      report_id uuid NOT NULL REFERENCES report(id) ON DELETE CASCADE,
      file_link text NOT NULL,
      captured_at timestamptz NOT NULL DEFAULT now(),
      metadata jsonb DEFAULT '{}'::jsonb
    );

    CREATE TABLE IF NOT EXISTS report_checkbox_answer (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      report_id uuid NOT NULL REFERENCES report(id) ON DELETE CASCADE,
      checkbox_option_id uuid NOT NULL REFERENCES checkbox_option(id) ON DELETE RESTRICT,
      checked boolean NOT NULL,
      created_at timestamptz NOT NULL DEFAULT now(),
      UNIQUE (report_id, checkbox_option_id)
    );

    CREATE TABLE IF NOT EXISTS report_rating_answer (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      report_id uuid NOT NULL REFERENCES report(id) ON DELETE CASCADE,
      rating_option_id uuid NOT NULL REFERENCES rating_option(id) ON DELETE RESTRICT,
      value smallint NOT NULL CHECK (value >= 0 AND value <= 5),
      created_at timestamptz NOT NULL DEFAULT now(),
      UNIQUE (report_id, rating_option_id)
    );

    CREATE INDEX IF NOT EXISTS idx_report_site_submitted_at ON report(site_id, submitted_at DESC);
    CREATE INDEX IF NOT EXISTS idx_report_photo_report ON report_photo(report_id);
    CREATE INDEX IF NOT EXISTS idx_report_checkbox_report ON report_checkbox_answer(report_id);
    CREATE INDEX IF NOT EXISTS idx_report_rating_report ON report_rating_answer(report_id);
    CREATE INDEX IF NOT EXISTS idx_site_rating_option_rating ON site_rating_option(rating_option_id);
    CREATE INDEX IF NOT EXISTS idx_site_checkbox_option_checkbox ON site_checkbox_option(checkbox_option_id);
    CREATE INDEX IF NOT EXISTS idx_report_checkbox_option ON report_checkbox_answer(checkbox_option_id);
    CREATE INDEX IF NOT EXISTS idx_report_rating_option ON report_rating_answer(rating_option_id);
    """

    with getConnection() as dbConnection:
        with dbConnection.cursor() as dbCursor:
            dbCursor.execute(schemaSql)
        dbConnection.commit()
