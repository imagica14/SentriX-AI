from typing import Any, Optional

from pydantic import BaseModel, Field


# ==================================================
# SENTRIX UNIFIED SECURITY EVENT
# ==================================================

class SecurityEvent(BaseModel):
    """
    Canonical event format used across SentriX-AI.

    Every supported log source should eventually be
    normalized into this structure.
    """

    # ==============================================
    # EVENT IDENTITY
    # ==============================================

    event_id: Optional[str] = None
    timestamp: Optional[str] = None


    # ==============================================
    # SOURCE INFORMATION
    # ==============================================

    source_type: str

    log_source: Optional[str] = None
    event_type: Optional[str] = None


    # ==============================================
    # HOST AND USER INFORMATION
    # ==============================================

    hostname: Optional[str] = None
    username: Optional[str] = None


    # ==============================================
    # NETWORK INFORMATION
    # ==============================================

    source_ip: Optional[str] = None
    destination_ip: Optional[str] = None

    source_port: Optional[int] = None
    destination_port: Optional[int] = None

    protocol: Optional[str] = None


    # ==============================================
    # EVENT ACTION
    # ==============================================

    action: Optional[str] = None
    status: Optional[str] = None


    # ==============================================
    # PROCESS INFORMATION
    # ==============================================

    process_name: Optional[str] = None
    process_id: Optional[str] = None
    parent_process: Optional[str] = None


    # ==============================================
    # SECURITY CONTEXT
    # ==============================================

    severity: Optional[str] = None
    category: Optional[str] = None


    # ==============================================
    # RAW EVIDENCE
    # ==============================================

    domain: Optional[str] = Field(None,max_length=253)
    sha256: Optional[str] = Field(None,pattern=r"^[a-fA-F0-9]{64}$")

    raw_event: dict[str, Any] = Field(
        default_factory=dict
    )