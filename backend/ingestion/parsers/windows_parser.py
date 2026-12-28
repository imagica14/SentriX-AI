import re
from pathlib import Path

from backend.schemas.security_event import SecurityEvent


def parse_windows_file(file_path):
    """
    Parses simplified Windows Event Log exports into the
    unified SecurityEvent schema.

    Expected format:

    timestamp | hostname | event_id | username | source_ip | message
    """

    events = []

    file_path = Path(file_path)

    with open(
        file_path,
        "r",
        encoding="utf-8",
        errors="ignore"
    ) as file:

        for index, line in enumerate(file, start=1):

            line = line.strip()

            if not line:
                continue

            parts = [
                part.strip()
                for part in line.split("|")
            ]

            if len(parts) < 6:
                continue

            timestamp = parts[0]
            hostname = parts[1]
            windows_event_id = parts[2]
            username = parts[3] or None
            source_ip = parts[4] or None
            message = parts[5]

            event_type = None
            status = None

            # ==========================================
            # WINDOWS EVENT CLASSIFICATION
            # ==========================================

            if windows_event_id == "4625":

                event_type = "authentication_failure"
                status = "FAILED"

            elif windows_event_id == "4624":

                event_type = "authentication_success"
                status = "SUCCESS"

            elif windows_event_id == "4688":

                event_type = "process_creation"
                status = "SUCCESS"

            elif windows_event_id == "4672":

                event_type = "privileged_logon"
                status = "SUCCESS"

            else:

                event_type = "windows_event"

            # ==========================================
            # EXTRACT PROCESS NAME IF PRESENT
            # ==========================================

            process_name = None

            process_match = re.search(
                r"\b(?:Process|process)[=:]\s*([^\s]+)",
                message
            )

            parent = re.search(r"\bParentProcess[=:]\s*([^\s]+)",message,re.I)
            if process_match:

                process_name = process_match.group(1)

            # ==========================================
            # CREATE UNIFIED SECURITY EVENT
            # ==========================================

            event = SecurityEvent(

                event_id=f"windows-{index}",

                timestamp=timestamp,

                source_type="windows",

                log_source=file_path.name,

                event_type=event_type,

                hostname=hostname,

                username=username,

                source_ip=source_ip,

                process_name=process_name,
                parent_process=parent.group(1) if parent else None,

                status=status,

                raw_event={
                    "windows_event_id": windows_event_id,
                    "message": message,
                    "original_log": line
                }
            )

            events.append(event)

    return events