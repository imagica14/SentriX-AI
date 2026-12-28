"""Start an isolated synthetic console bound to loopback. No production writes."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os

import uvicorn


def seed(app=None):
    from backend.services.incident_service import create_incident
    from backend.services.event_memory import remember
    from backend.schemas.security_event import SecurityEvent
    from backend.routers.casebook import link, annotate, Note
    if app is None:
        from backend.main import app

    app.state.synthetic = True
    create_incident(2, "DoS", "DoS attacks-Hulk", .64, "MEDIUM", "HIGH", True)
    create_incident(1, "Bot", "Bot", .81, "HIGH", "LOW", False)
    case = create_incident(0, "Brute Force", "SSH-Bruteforce", .88, "HIGH", "LOW", False)
    events = [SecurityEvent(event_id=f"demo-{i}", source_type="linux", log_source="synthetic",
                            username="demo-operator", hostname="lab-gateway", source_ip="192.0.2.17",
                            timestamp=f"2026-01-10T09:0{i}:00Z",
                            event_type="authentication_failure" if i < 4 else "authentication_success",
                            status="FAILED" if i < 4 else "SUCCESS") for i in range(5)]
    refs = remember(events)
    link(case, refs[-1])
    annotate(case, Note(kind="hypothesis", text="Verify the later sign-in with the account owner."))
    return app


if __name__ == "__main__":
    from backend.services import database
    with TemporaryDirectory(prefix="sentrix-replay-") as tmp:
        database.DATABASE_PATH = Path(tmp) / "demo.db"
        os.environ.pop("SENTRIX_FEED", None)
        from backend.local_copilot import managed
        with managed():
            uvicorn.run(seed(), host="127.0.0.1", port=8765, access_log=False)
