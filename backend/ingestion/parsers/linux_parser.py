import re
from pathlib import Path

from backend.schemas.security_event import SecurityEvent


def parse_linux_file(file_path):
    """
    Parses Linux authentication and system log files
    into the unified SecurityEvent schema.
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

            hostname = None
            process_name = None
            process_id = None
            username = None
            source_ip = None
            event_type = None
            status = None
            timestamp = None
            message = line

            # Typical Linux syslog format:
            #
            # Aug 23 10:15:01 hostname sshd[1024]: message

            match = re.match(
                r"^(\w{3}\s+\d+\s+\d+:\d+:\d+)\s+"
                r"(\S+)\s+"
                r"([^\[]+)"
                r"(?:\[(\d+)\])?:\s*(.*)$",
                line
            )

            if match:

                timestamp = match.group(1)

                hostname = match.group(2)

                process_name = match.group(3).strip()

                process_id = match.group(4)

                message = match.group(5)

            # ==========================================
            # DETECT AUTHENTICATION EVENTS
            # ==========================================

            if "Failed password" in message:

                event_type = "authentication_failure"

                status = "FAILED"

            elif "Accepted password" in message:

                event_type = "authentication_success"

                status = "SUCCESS"

            elif "Accepted publickey" in message:

                event_type = "authentication_success"

                status = "SUCCESS"

            # ==========================================
            # DETECT SUDO EVENTS
            # ==========================================

            elif "sudo" in process_name.lower():

                event_type = "privilege_execution"

                status = "SUCCESS"

            # ==========================================
            # EXTRACT USERNAME
            # ==========================================

            username_match = re.search(
                r"for (?:invalid user )?(\S+)",
                message
            )

            if username_match:

                username = username_match.group(1)

            # Extract username from sudo logs
            if username is None and process_name:

                if "sudo" in process_name.lower():

                    sudo_match = re.match(
                        r"(\S+)\s*:",
                        message
                    )

                    if sudo_match:

                        username = sudo_match.group(1)

            # ==========================================
            # EXTRACT SOURCE IP
            # ==========================================

            ip_match = re.search(
                r"from (\d{1,3}(?:\.\d{1,3}){3})",
                message
            )

            if ip_match:

                source_ip = ip_match.group(1)

            # ==========================================
            # CREATE UNIFIED SECURITY EVENT
            # ==========================================

            event = SecurityEvent(

                event_id=f"linux-{index}",

                timestamp=timestamp,

                source_type="linux",

                log_source=file_path.name,

                event_type=event_type,

                hostname=hostname,

                username=username,

                source_ip=source_ip,

                process_name=process_name,

                process_id=process_id,

                status=status,

                raw_event={
                    "message": message,
                    "original_log": line
                }
            )

            events.append(event)

    return events