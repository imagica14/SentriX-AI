import json
from backend.services.database import (
    get_connection,
    initialize_database
)


# ==================================================
# CREATE INCIDENT
# ==================================================

def create_incident(
    record_id,
    predicted_family,
    predicted_attack,
    confidence,
    risk_level,
    ambiguity_level,
    review_required,
    upload_digest=None,
    model_evidence=None
):
    """
    Creates and stores a new security incident.
    """

    initialize_database()

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        INSERT INTO incidents (
            record_id,
            predicted_family,
            predicted_attack,
            confidence,
            risk_level,
            ambiguity_level,
            review_required, upload_digest
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            record_id,
            predicted_family,
            predicted_attack,
            confidence,
            risk_level,
            ambiguity_level,
            int(review_required), upload_digest
        )
    )

    incident_id = cursor.lastrowid
    if model_evidence is not None:
        cursor.execute("INSERT INTO model_evidence(incident_id,details) VALUES(?,?)",
                       (incident_id, json.dumps(model_evidence, allow_nan=False)))
    connection.commit()

    connection.close()

    return incident_id


# ==================================================
# GET SINGLE INCIDENT
# ==================================================

def get_incident(incident_id):
    """
    Retrieves a single incident by ID.
    """

    initialize_database()

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT id,record_id,predicted_family,predicted_attack,confidence,risk_level,
               ambiguity_level,review_required,status,analyst_notes,resolution,created_at,updated_at
        FROM incidents
        WHERE id = ?
        """,
        (incident_id,)
    )

    incident = cursor.fetchone()

    connection.close()

    if incident is None:
        return None

    return dict(incident)


# ==================================================
# GET ALL OPEN INCIDENTS
# ==================================================

def get_open_incidents():
    """
    Returns all incidents that are currently OPEN.
    """

    initialize_database()

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT id,record_id,predicted_family,predicted_attack,confidence,risk_level,
               ambiguity_level,review_required,status,analyst_notes,resolution,created_at,updated_at
        FROM incidents
        WHERE status = 'OPEN'
        ORDER BY created_at DESC
        """
    )

    incidents = cursor.fetchall()

    connection.close()

    return [
        dict(incident)
        for incident in incidents
    ]


# ==================================================
# UPDATE INCIDENT STATUS
# ==================================================

def update_incident_status(
    incident_id,
    status,
    analyst_notes=None,
    resolution=None
):
    """
    Updates the incident status and optional analyst
    information.
    """

    initialize_database()

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        UPDATE incidents
        SET
            status = ?,
            analyst_notes = COALESCE(
                ?,
                analyst_notes
            ),
            resolution = COALESCE(
                ?,
                resolution
            ),
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (
            status,
            analyst_notes,
            resolution,
            incident_id
        )
    )

    connection.commit()

    updated = cursor.rowcount

    connection.close()

    return updated > 0


# ==================================================
# INCIDENT ELIGIBILITY
# ==================================================

def incident_should_be_created(
    predicted_family,
    risk_level,
    review_required
):
    """
    Determines whether an AI prediction should become
    an analyst incident.
    """

    # Never create an incident for benign traffic
    if str(predicted_family).strip().lower() == "benign":
        return False

    # High-risk threats always become incidents
    if str(risk_level).upper() in [
        "CRITICAL",
        "HIGH"
    ]:
        return True

    # Ambiguous predictions should be reviewed
    if bool(review_required):
        return True

    return False


# ==================================================
# CHECK FOR DUPLICATE INCIDENT
# ==================================================

def find_existing_incident(
    record_id,
    predicted_attack,
    upload_digest=None
):
    """
    Checks whether an OPEN incident already exists
    for the same record and predicted attack.
    """

    initialize_database()

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT id,record_id,predicted_family,predicted_attack,confidence,risk_level,
               ambiguity_level,review_required,status,analyst_notes,resolution,created_at,updated_at
        FROM incidents
        WHERE
            record_id = ?
            AND predicted_attack = ?
            AND upload_digest IS ?
            AND status = 'OPEN'
        LIMIT 1
        """,
        (
            int(record_id),
            str(predicted_attack), upload_digest
        )
    )

    incident = cursor.fetchone()

    connection.close()

    if incident is None:
        return None

    return dict(incident)


# ==================================================
# SAFE INCIDENT CREATION PIPELINE
# ==================================================

def create_incident_if_needed(
    record_id,
    predicted_family,
    predicted_attack,
    confidence,
    risk_level,
    ambiguity_level,
    review_required,
    upload_digest=None,
    model_evidence=None
):
    """
    Creates an incident only when:

    1. The prediction meets incident criteria
    2. No matching OPEN incident already exists
    """

    # Step 1: Check whether this prediction
    # should become an incident
    should_create = incident_should_be_created(
        predicted_family=predicted_family,
        risk_level=risk_level,
        review_required=review_required
    )

    if not should_create:
        return {
            "created": False,
            "reason": (
                "Prediction does not meet "
                "incident criteria"
            ),
            "incident_id": None
        }

    # Step 2: Check for duplicate open incident
    existing_incident = find_existing_incident(
        record_id=record_id,
        predicted_attack=predicted_attack,
        upload_digest=upload_digest
    )

    if existing_incident is not None:
        return {
            "created": False,
            "reason": (
                "Matching open incident "
                "already exists"
            ),
            "incident_id": existing_incident["id"]
        }

    # Step 3: Create new incident
    incident_id = create_incident(
        record_id=record_id,
        predicted_family=predicted_family,
        predicted_attack=predicted_attack,
        confidence=confidence,
        risk_level=risk_level,
        ambiguity_level=ambiguity_level,
        model_evidence=model_evidence,
        upload_digest=upload_digest,
        review_required=review_required
    )

    return {
        "created": True,
        "reason": "New security incident created",
        "incident_id": incident_id
    }