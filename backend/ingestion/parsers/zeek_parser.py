import csv
import re
from pathlib import Path

from backend.schemas.security_event import SecurityEvent


def convert_value(value):
    """
    Converts Zeek empty and unset values to None.
    """

    if value in {"-", "(empty)", ""}:
        return None

    return value


def parse_zeek_file(file_path):
    """
    Parses Zeek connection, HTTP and DNS query files into the unified
    SecurityEvent schema.

    Expected Zeek conn.log format:

    #separator \\x09
    #fields ts uid id.orig_h id.orig_p id.resp_h id.resp_p
    proto service duration orig_bytes resp_bytes conn_state
    local_orig local_resp missed_bytes history
    orig_pkts orig_ip_bytes resp_pkts resp_ip_bytes

    The parser also supports simplified tab-separated
    Zeek connection logs.
    """

    events = []

    file_path = Path(file_path)

    field_names = None

    with open(
        file_path,
        "r",
        encoding="utf-8",
        errors="ignore"
    ) as file:

        for line in file:

            line = line.strip()

            if not line:
                continue

            # ------------------------------------------
            # READ ZEEK FIELD DEFINITIONS
            # ------------------------------------------

            if line.startswith("#fields"):

                field_names = line.split("\t")[1:]

                continue

            # Ignore other Zeek metadata
            if line.startswith("#"):
                continue

            # Cannot parse data without field names
            if field_names is None:
                continue

            values = line.split("\t")

            # Skip malformed rows
            if len(values) != len(field_names):
                continue

            record = dict(
                zip(field_names, values)
            )

            # ------------------------------------------
            # EXTRACT CORE CONNECTION INFORMATION
            # ------------------------------------------

            timestamp = convert_value(
                record.get("ts")
            )

            source_ip = convert_value(
                record.get("id.orig_h")
            )

            destination_ip = convert_value(
                record.get("id.resp_h")
            )

            source_port = convert_value(
                record.get("id.orig_p")
            )

            destination_port = convert_value(
                record.get("id.resp_p")
            )

            protocol = convert_value(
                record.get("proto")
            )

            service = convert_value(
                record.get("service")
            )

            connection_state = convert_value(
                record.get("conn_state")
            )

            # ------------------------------------------
            # CREATE EVENT TYPE
            # ------------------------------------------

            event_type = "network_connection"

            query=convert_value(record.get("query"))
            method=convert_value(record.get("method"))
            http="method" in record and "status_code" in record
            if http:
                connection_state=convert_value(record.get("status_code"))
                if (not method or not re.fullmatch(r"[A-Z]{1,16}",method)
                        or (connection_state and not re.fullmatch(r"[1-5][0-9]{2}",connection_state))):
                    raise ValueError("Invalid HTTP log metadata")
                event_type="http_transaction"
                protocol="HTTP"
                query=None
                host=convert_value(record.get("host"))
                if host and not re.fullmatch(r"[a-zA-Z0-9.-]{1,253}",host):
                    host=None
                # Never retain cookies, credentials, full URLs or query strings from HTTP.
                record={k:v for k,v in record.items() if k in {
                    "ts","uid","id.orig_h","id.orig_p","id.resp_h","id.resp_p","method","status_code"}}
            elif query:
                event_type="dns_query"
                connection_state=convert_value(record.get("rcode_name"))
            elif service:
                event_type = f"{service}_connection"

            # ------------------------------------------
            # CREATE UNIFIED SECURITY EVENT
            # ------------------------------------------

            event = SecurityEvent(

                event_id=(
                    f"zeek-"
                    f"{len(events) + 1}"
                ),

                timestamp=timestamp,

                source_type="zeek",

                log_source="http.log" if http else file_path.name,

                event_type=event_type,

                source_ip=source_ip,

                destination_ip=destination_ip,

                source_port=(
                    int(source_port)
                    if source_port
                    else None
                ),

                destination_port=(
                    int(destination_port)
                    if destination_port
                    else None
                ),

                protocol=protocol.upper()
                if protocol
                else None,

                status=connection_state,
                domain=(host.rstrip(".").lower() if host else None) if http else (query.rstrip(".").lower() if query else None),
                category=method if http else (convert_value(record.get("qtype_name")) if query else None),

                raw_event={
                    "uid": convert_value(
                        record.get("uid")
                    ),
                    "service": service,
                    "duration": convert_value(
                        record.get("duration")
                    ),
                    "orig_bytes": convert_value(
                        record.get("orig_bytes")
                    ),
                    "resp_bytes": convert_value(
                        record.get("resp_bytes")
                    ),
                    "conn_state": connection_state,
                    "original_record": record
                }
            )

            events.append(event)

    return events