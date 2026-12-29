import os
import sqlite3
from backend.access import ACTOR
from pathlib import Path


DATABASE_PATH = Path(os.getenv("SENTRIX_DB", "backend/data/sentrix.db"))


def get_connection():
    DATABASE_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    connection = sqlite3.connect(DATABASE_PATH)

    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    connection.create_function("request_actor",0,ACTOR.get)

    return connection


def initialize_database():

    connection = get_connection()

    cursor = connection.cursor()

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS incidents (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            record_id INTEGER,

            predicted_family TEXT NOT NULL,

            predicted_attack TEXT NOT NULL,

            confidence REAL,

            risk_level TEXT,

            ambiguity_level TEXT,

            review_required INTEGER,

            status TEXT DEFAULT 'OPEN',

            analyst_notes TEXT DEFAULT '',

            resolution TEXT DEFAULT '',

            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP

        )
        """
    )

    if "upload_digest" not in {row[1] for row in cursor.execute("PRAGMA table_info(incidents)")}:
        cursor.execute("ALTER TABLE incidents ADD COLUMN upload_digest TEXT")
    cursor.executescript("""
        CREATE INDEX IF NOT EXISTS incident_upload ON incidents(upload_digest,record_id,predicted_attack,status);
        CREATE TABLE IF NOT EXISTS model_evidence(
            incident_id INTEGER PRIMARY KEY REFERENCES incidents(id),
            details TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS case_history (
            id INTEGER PRIMARY KEY,
            incident_id INTEGER NOT NULL REFERENCES incidents(id),
            action TEXT NOT NULL,
            previous_status TEXT,
            next_status TEXT,
            notes TEXT,
            resolution TEXT,
            evidence_ref TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(incident_id, evidence_ref)
        );
        CREATE TABLE IF NOT EXISTS note_receipts(
            actor TEXT NOT NULL, request_id TEXT NOT NULL,
            entry INTEGER NOT NULL UNIQUE REFERENCES case_history(id),
            PRIMARY KEY(actor,request_id)
        );
        CREATE TABLE IF NOT EXISTS case_authors(
            entry INTEGER PRIMARY KEY REFERENCES case_history(id), actor TEXT NOT NULL
        );
        CREATE TRIGGER IF NOT EXISTS identify_actor AFTER INSERT ON case_history
        BEGIN
            INSERT INTO case_authors(entry,actor) VALUES(NEW.id,request_actor());
        END;
        CREATE TRIGGER IF NOT EXISTS no_history_update BEFORE UPDATE ON case_history
        BEGIN SELECT RAISE(ABORT,'Append-only history'); END;
        CREATE TRIGGER IF NOT EXISTS no_history_delete BEFORE DELETE ON case_history
        BEGIN SELECT RAISE(ABORT,'Append-only history'); END;
        CREATE TRIGGER IF NOT EXISTS no_actor_update BEFORE UPDATE ON case_authors
        BEGIN SELECT RAISE(ABORT,'Append-only authors'); END;
        CREATE TRIGGER IF NOT EXISTS no_actor_delete BEFORE DELETE ON case_authors
        BEGIN SELECT RAISE(ABORT,'Append-only authors'); END;
        CREATE INDEX IF NOT EXISTS case_by_incident ON case_history(incident_id, id);
        CREATE TRIGGER IF NOT EXISTS record_case_update
        AFTER UPDATE OF status, analyst_notes, resolution ON incidents
        BEGIN
            INSERT INTO case_history(incident_id, action, previous_status, next_status, notes, resolution)
            VALUES(NEW.id, 'review', OLD.status, NEW.status, NEW.analyst_notes, NEW.resolution);
        END;
    """)
    connection.commit()
    connection.close()