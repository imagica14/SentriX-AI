"""Start only with mounted, pre-approved model bytes and a separate staging DB."""
from pathlib import Path
from backend.inventory import verify, require_reviewed_runtime
import os

from backend.access import credentials
from backend.services.database import initialize_database, get_connection
from backend.services.event_memory import setup
from contextlib import closing


def start():
    if os.getenv("SENTRIX_MODE") != "staging" or not os.getenv("SENTRIX_HOST") or not os.getenv("SENTRIX_DB"):
        raise RuntimeError("Missing staging configuration")
    require_reviewed_runtime()
    credentials()
    verify(Path("ai_engine/saved_models/models"))
    initialize_database()
    with closing(get_connection()) as db:
        setup(db)
    import uvicorn
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, access_log=False,
                proxy_headers=False, limit_concurrency=12, server_header=False)


if __name__ == "__main__":
    start()
