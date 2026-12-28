import csv
from pathlib import Path
from typing import Any

from backend.schemas.security_event import SecurityEvent


# ==================================================
# NETWORK LOG PARSER
# ==================================================

def get_value(
    row: dict[str, Any],
    possible_keys: list[str]
) -> Any:
    """
    Returns the first available value from a list
    of possible column names.
    """

    for key in possible_keys:

        if key in row and row[key] not in [
            None,
            ""
        ]:
            return row[key]

    return None


# ==================================================
# SAFE INTEGER CONVERSION
# ==================================================

def to_int(value: Any) -> int | None:
    """
    Converts a value to an integer when possible.
    """

    if value is None or value == "":
        return None

    try:
        return int(float(value))

    except (
        ValueError,
        TypeError
    ):
        return None


# ==================================================
# PARSE NETWORK CSV
# ==================================================

def parse_network_file(
    file_path: str
) -> list[SecurityEvent]:
    """
    Parses a network CSV file and converts each row
    into the SentriX unified SecurityEvent schema.
    """

    path = Path(file_path)

    if not path.exists():

        raise FileNotFoundError(
            f"Network file not found: {file_path}"
        )


    events = []


    with open(
        path,
        mode="r",
        encoding="utf-8",
        newline=""
    ) as file:

        reader = csv.DictReader(file)
        if not reader.fieldnames:
            return []
        names=[name.strip().lstrip("\ufeff") for name in reader.fieldnames]
        if len(set(names)) != len(names):
            raise ValueError("Ambiguous flow headers")
        reader.fieldnames=names


        for index, row in enumerate(
            reader,
            start=1
        ):

            if None in row:
                raise ValueError("Unexpected flow fields")
            label=get_value(row,["Label","label","Attack","attack"])
            if "Attempted Category" in row:
                # Liu et al., IEEE CNS 2022. Ground truth only, never a feature.
                if int(row["Attempted Category"]) != -1 or (label or "").lower()=="benign":
                    label="Benign"
            event = SecurityEvent(
                timestamp=get_value(row,["Timestamp","timestamp"]),

                event_id=f"network-{index}",

                source_type="network",

                log_source=path.name,


                # ----------------------------------
                # NETWORK INFORMATION
                # ----------------------------------

                source_ip=get_value(
                    row,
                    [
                        "Source IP",
                        "Src IP",
                        "src_ip",
                        "source_ip"
                    ]
                ),

                destination_ip=get_value(
                    row,
                    [
                        "Destination IP",
                        "Dst IP",
                        "dst_ip",
                        "destination_ip"
                    ]
                ),

                source_port=to_int(
                    get_value(
                        row,
                        [
                            "Source Port",
                            "Src Port",
                            "src_port",
                            "source_port"
                        ]
                    )
                ),

                destination_port=to_int(
                    get_value(
                        row,
                        [
                            "Destination Port",
                            "Dst Port",
                            "dst_port",
                            "destination_port"
                        ]
                    )
                ),

                protocol=get_value(
                    row,
                    [
                        "Protocol",
                        "protocol"
                    ]
                ),


                # ----------------------------------
                # SECURITY CONTEXT
                # ----------------------------------

                category=label,

                # ----------------------------------
                # RAW EVIDENCE
                # ----------------------------------

                raw_event=row
            )

            events.append(event)


    return events