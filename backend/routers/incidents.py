from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.services.incident_service import (
    get_incident,
    get_open_incidents,
    update_incident_status
)


router = APIRouter(
    prefix="/incidents",
    tags=["Incidents"]
)


# ==================================================
# REQUEST MODEL
# ==================================================

class IncidentUpdate(BaseModel):

    status: str
    analyst_notes: str | None = Field(None, max_length=4000)
    resolution: str | None = Field(None, max_length=4000)


# ==================================================
# GET ALL OPEN INCIDENTS
# ==================================================

@router.get("/")
def list_open_incidents():

    incidents = get_open_incidents()

    return {
        "count": len(incidents),
        "incidents": incidents
    }


# ==================================================
# GET INCIDENT BY ID
# ==================================================

@router.get("/{incident_id}")
def get_incident_by_id(incident_id: int):

    incident = get_incident(incident_id)

    if incident is None:

        raise HTTPException(
            status_code=404,
            detail="Incident not found"
        )

    return incident


# ==================================================
# UPDATE INCIDENT
# ==================================================

@router.put("/{incident_id}/status")
def update_incident(

    incident_id: int,
    data: IncidentUpdate
):

    # Check whether incident exists
    incident = get_incident(incident_id)

    if incident is None:

        raise HTTPException(
            status_code=404,
            detail="Incident not found"
        )


    # Allowed workflow states
    allowed_statuses = [
        "OPEN",
        "INVESTIGATING",
        "RESOLVED",
        "FALSE_POSITIVE"
    ]


    status = data.status.upper()


    if status not in allowed_statuses:

        raise HTTPException(
            status_code=400,
            detail=(
                "Invalid status. Allowed values: "
                "OPEN, INVESTIGATING, RESOLVED, "
                "FALSE_POSITIVE"
            )
        )


    # Update incident
    updated = update_incident_status(

        incident_id=incident_id,

        status=status,

        analyst_notes=data.analyst_notes,

        resolution=data.resolution
    )


    if not updated:

        raise HTTPException(
            status_code=500,
            detail="Incident could not be updated"
        )


    # Fetch updated incident
    updated_incident = get_incident(
        incident_id
    )


    return {

        "message":
            "Incident updated successfully",

        "incident":
            updated_incident
    }