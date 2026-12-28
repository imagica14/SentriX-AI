"""Exercise real middleware and routing in a fresh staging-mode process."""
import asyncio
from base64 import b64encode
import json
import os
from pathlib import Path
import secrets
from tempfile import TemporaryDirectory


async def smoke(tmp):
    users = {role: {"role": role, "token": secrets.token_urlsafe(36)}
             for role in ("viewer", "analyst", "admin")}
    accounts = tmp / "accounts"
    accounts.write_text(json.dumps(users))
    os.environ.update(SENTRIX_MODE="staging", SENTRIX_HOST="test.invalid",
                      SENTRIX_USERS_FILE=str(accounts), SENTRIX_DB=str(tmp / "scratch.db"))
    from ops.staging import verify
    verify(Path("ai_engine/saved_models/models"))
    from backend.main import app

    async def get(path, role="", method="GET"):
        headers = [(b"host", b"test.invalid"), (b"content-length", b"0")]
        if role:
            token = b64encode((role+":"+users[role]["token"]).encode())
            headers.append((b"authorization", b"Basic "+token))
        responses = []

        async def send(message):
            responses.append(message)

        async def receive():
            return {"type":"http.request","body":b""}

        await app(dict(type="http", method=method, path=path, scheme="https", headers=headers,
                       query_string=b"", http_version="1.1"), receive, send)
        return responses[0]["status"]

    from backend.services.incident_service import create_incident
    case = create_incident(1,"Bot","Bot",.9,"HIGH","LOW",False)
    assert await get(f"/incidents/{case}/brief.pdf","viewer")==200
    assert await get("/ready") == 200
    assert await get("/console/data") == 401
    assert await get("/console/data","viewer") == 200
    assert await get("/predict","viewer","POST") == 403
    assert await get("/predict","analyst","POST") == 422
    assert await get("/metrics","analyst") == 403
    assert await get("/metrics","admin") == 200
    assert await get("/docs","admin") == 404
    print("Staging ASGI checks passed")


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        asyncio.run(smoke(Path(folder)))
