from pathlib import Path

from backend.schemas.security_event import SecurityEvent


def parse_firewall_file(file_path):
    """
    Parses simplified firewall logs into the unified
    SecurityEvent schema.

    Expected format:

    timestamp | hostname | action | protocol | source_ip |
    source_port | destination_ip | destination_port | message
    """

    events = []

    file_path = Path(file_path)

    with open(
        file_path,
        "r",
        encoding="utf-8",
        errors="ignore"
    ) as file:

        # Counts only valid, non-empty parsed events
        event_counter = 0

        for line in file:

            line = line.strip()

            # Skip empty lines
            if not line:
                continue

            parts = [
                part.strip()
                for part in line.split("|")
            ]

            # Skip malformed records
            if len(parts) < 9:
                continue

            # Increment only for a valid event
            event_counter += 1

            timestamp = parts[0]
            hostname = parts[1]
            action = parts[2].upper()
            protocol = parts[3].upper()

            source_ip = parts[4] or None
            source_port = parts[5] or None

            destination_ip = parts[6] or None
            destination_port = parts[7] or None

            message = parts[8]

            # ==========================================
            # SAFE PORT CONVERSION
            # ==========================================

            try:
                source_port = int(source_port)

            except (ValueError, TypeError):
                source_port = None

            try:
                destination_port = int(destination_port)

            except (ValueError, TypeError):
                destination_port = None

            # ==========================================
            # EVENT CLASSIFICATION
            # ==========================================

            event_type = "network_connection"
            status = None
            severity = None

            if action == "BLOCK":

                event_type = "firewall_block"
                status = "BLOCKED"
                severity = "MEDIUM"

            elif action == "ALLOW":

                event_type = "firewall_allow"
                status = "ALLOWED"

            elif action == "DENY":

                event_type = "firewall_deny"
                status = "DENIED"
                severity = "HIGH"

            elif action == "DROP":

                event_type = "firewall_drop"
                status = "DROPPED"
                severity = "HIGH"

            # ==========================================
            # MESSAGE-BASED THREAT DETECTION
            # ==========================================

            message_lower = message.lower()

            suspicious_keywords = [
                "port scan",
                "brute force",
                "malware",
                "exploit",
                "ddos",
                "attack"
            ]

            if any(
                keyword in message_lower
                for keyword in suspicious_keywords
            ):

                event_type = (
                    "suspicious_firewall_activity"
                )

                if severity is None:
                    severity = "HIGH"

            # ==========================================
            # CREATE UNIFIED SECURITY EVENT
            # ==========================================

            event = SecurityEvent(

                event_id=(
                    f"firewall-{event_counter}"
                ),

                timestamp=timestamp,

                source_type="firewall",

                log_source=file_path.name,

                event_type=event_type,

                hostname=hostname,

                source_ip=source_ip,

                destination_ip=destination_ip,

                source_port=source_port,

                destination_port=destination_port,

                protocol=protocol,

                action=action,

                status=status,

                severity=severity,
                category=next((keyword for keyword in suspicious_keywords if keyword in message_lower),None),

                raw_event={
                    "message": message,
                    "original_log": line
                }
            )

            events.append(event)

    return events