from pathlib import Path

from backend.schemas.security_event import SecurityEvent

from backend.ingestion.parsers.network_parser import (
    parse_network_file
)

from backend.ingestion.parsers.windows_parser import (
    parse_windows_file
)

from backend.ingestion.parsers.linux_parser import (
    parse_linux_file
)

from backend.ingestion.parsers.zeek_parser import (
    parse_zeek_file
)

from backend.ingestion.parsers.firewall_parser import (
    parse_firewall_file
)


# ==================================================
# SUPPORTED LOG SOURCES
# ==================================================

SUPPORTED_SOURCES = [
    "network",
    "windows",
    "linux",
    "zeek",
    "firewall"
]


# ==================================================
# SOURCE DETECTION
# ==================================================

def detect_source(file_path: str) -> str:
    """
    Attempts to identify the security log source
    based on the file name and path.
    """

    path = Path(file_path)

    filename = path.name.lower()

    full_path = str(path).lower()


    # ==============================================
    # ZEEK
    # ==============================================

    if filename in [
        "conn.log",
        "dns.log",
        "http.log",
        "ssl.log",
        "notice.log"
    ]:
        return "zeek"


    # ==============================================
    # WINDOWS
    # ==============================================

    if (
        "windows" in full_path
        or "security.log" in filename
        or "evtx" in filename
        or "eventlog" in filename
    ):
        return "windows"


    # ==============================================
    # LINUX
    # ==============================================

    if filename in [
        "auth.log",
        "syslog",
        "secure",
        "audit.log"
    ]:
        return "linux"


    # ==============================================
    # FIREWALL
    # ==============================================

    if (
        "firewall" in full_path
        or "firewall" in filename
        or "pf" in filename
        or "iptables" in filename
    ):
        return "firewall"


    # ==============================================
    # NETWORK DATASET
    # ==============================================

    if filename.endswith(".csv"):
        return "network"


    return "unknown"


# ==================================================
# EVENT VALIDATION
# ==================================================

def validate_event(
    event: SecurityEvent
) -> SecurityEvent:
    """
    Ensures that an event is a valid SentriX
    SecurityEvent.
    """

    if not event.event_id:

        raise ValueError(
            "Security event must contain an event_id"
        )


    if not event.source_type:

        raise ValueError(
            "Security event must contain a source_type"
        )


    if event.source_type not in SUPPORTED_SOURCES:

        raise ValueError(
            f"Unsupported source type: "
            f"{event.source_type}"
        )


    if not event.log_source:

        raise ValueError(
            "Security event must contain a log_source"
        )


    return event


# ==================================================
# SINGLE EVENT INGESTION
# ==================================================

def ingest_event(
    event: SecurityEvent
) -> SecurityEvent:
    """
    Validates and ingests a single security event.
    """

    validated_event = validate_event(event)

    return validated_event


# ==================================================
# FILE INGESTION
# ==================================================

def ingest_file(
    file_path: str
) -> list[SecurityEvent]:
    """
    Central SentriX ingestion pipeline.

    Workflow:

        File
         ↓
        Detect Source
         ↓
        Select Parser
         ↓
        Parse Events
         ↓
        Validate Events
         ↓
        Return Unified SecurityEvents
    """

    path = Path(file_path)


    # ==============================================
    # CHECK FILE EXISTS
    # ==============================================

    if not path.exists():

        raise FileNotFoundError(
            f"File not found: {file_path}"
        )


    # ==============================================
    # DETECT SOURCE
    # ==============================================

    source = detect_source(
        str(path)
    )


    if source == "unknown":

        raise ValueError(
            f"Unable to detect log source "
            f"for file: {file_path}"
        )


    # ==============================================
    # ROUTE TO CORRECT PARSER
    # ==============================================

    if source == "network":

        events = parse_network_file(
            str(path)
        )


    elif source == "windows":

        events = parse_windows_file(
            str(path)
        )


    elif source == "linux":

        events = parse_linux_file(
            str(path)
        )


    elif source == "zeek":

        events = parse_zeek_file(
            str(path)
        )


    elif source == "firewall":

        events = parse_firewall_file(
            str(path)
        )


    else:

        raise ValueError(
            f"No parser available "
            f"for source: {source}"
        )


    # ==============================================
    # VALIDATE ALL EVENTS
    # ==============================================

    validated_events = []


    for event in events:

        validated_event = ingest_event(
            event
        )

        validated_events.append(
            validated_event
        )


    return validated_events


# ==================================================
# INGEST MULTIPLE FILES
# ==================================================

def ingest_files(
    file_paths: list[str]
) -> list[SecurityEvent]:
    """
    Ingests multiple security log files and returns
    all events in the unified SentriX format.
    """

    all_events = []


    for file_path in file_paths:

        events = ingest_file(
            file_path
        )

        all_events.extend(
            events
        )


    return all_events