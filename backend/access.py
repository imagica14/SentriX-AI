"""Loopback development and private TLS-terminated staging access."""
import asyncio
import base64
import re
from contextvars import ContextVar
from collections import Counter
import json
import os
from pathlib import Path
import secrets
from time import perf_counter

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse

COUNTS = Counter()
ACTOR = ContextVar("sentrix_actor", default="local")
LIMIT = 8_388_608


def credentials():
    users = json.loads(Path(os.environ["SENTRIX_USERS_FILE"]).read_text())
    if not isinstance(users, dict) or not users:
        raise ValueError("Missing staging users")
    tokens = set()
    for name, entry in users.items():
        if (not re.fullmatch(r"[a-zA-Z0-9_.@-]{1,80}", name) or not isinstance(entry,dict)
                or entry.get("role") not in ("viewer","analyst","admin")
                or not isinstance(entry.get("token"),str) or len(entry["token"].strip()) < 32
                or entry["token"] in tokens):
            raise ValueError("Invalid staging account")
        tokens.add(entry["token"])
    return users


class Guard:
    def __init__(self, app):
        self.app = app
        self.desktop = os.getenv("SENTRIX_DESKTOP") == "1"
        self.writes = 0
        self.mode = os.getenv("SENTRIX_MODE", "local")
        if self.mode not in ("local", "staging"):
            raise ValueError("Invalid mode")
        self.users = credentials() if self.mode == "staging" else {}
        self.host = os.getenv("SENTRIX_HOST", "").lower()
        if self.mode == "staging" and not self.host:
            raise ValueError("Missing staging host")

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        if not self.desktop or scope["method"] not in ("POST", "PUT", "PATCH", "DELETE"):
            return await self.dispatch(scope, receive, send)
        # One ASGI loop per desktop. Never queue additional upload bodies.
        if self.writes >= 4:
            return await JSONResponse({"detail": "Workspace busy"}, status_code=429,
                                      headers={"Retry-After": "2"})(scope, receive, send)
        self.writes += 1
        try:
            return await self.dispatch(scope, receive, send)
        finally:
            self.writes -= 1

    async def dispatch(self, scope, receive, send):
        start = perf_counter()
        headers = Headers(scope=scope)
        path = scope["path"]
        method = scope["method"]
        role = name = "local"
        host = headers.get("host", "").lower()

        async def respond(message):
            if message["type"] == "http.response.start":
                COUNTS[str(message["status"]//100)+"xx"] += 1
                COUNTS["response_ms"] += int((perf_counter()-start)*1000)
                output = MutableHeaders(scope=message)
                output["Cache-Control"] = "no-store"
                output["X-Content-Type-Options"] = "nosniff"
                output["Referrer-Policy"] = "no-referrer"
                if self.users or path == "/console":
                    output["Content-Security-Policy"] = ("default-src 'self'; style-src 'self' 'unsafe-inline'; "
                        "frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'self'")
            await send(message)

        async def reject(code):
            extra = {"WWW-Authenticate": 'Basic realm="SentriX"'} if code == 401 else {}
            await JSONResponse({"detail": "Request denied"}, status_code=code, headers=extra)(scope, receive, respond)

        if any(len(headers.getlist(key))>1 for key in ("authorization","host","content-length","origin")):
            return await reject(400)
        if self.users:
            if path not in ("/health", "/ready"):
                if host != self.host:
                    return await reject(403)
                try:
                    scheme, token = headers["authorization"].split(" ", 1)
                    name, provided = base64.b64decode(token, validate=True).decode().split(":", 1)
                    account = self.users[name]
                    if scheme.lower() != "basic" or not secrets.compare_digest(provided.encode(), account["token"].encode()):
                        return await reject(401)
                    role = account["role"]
                except (ValueError, KeyError):
                    return await reject(401)
                if role == "viewer" and method not in ("GET", "HEAD"):
                    return await reject(403)
                if path.rstrip("/") == "/metrics" and role != "admin":
                    return await reject(403)
        else:
            client = scope.get("client")
            if client and (client[0] not in ("127.0.0.1", "::1", "testclient") or
                           host.split(":")[0] not in ("127.0.0.1", "localhost", "testserver") and
                           host != "[::1]" and not host.startswith("[::1]:")):
                return await reject(403)
        if method not in ("GET", "HEAD"):
            expected = ("https://" if self.users else "http://") + host
            if headers.get("origin", expected) != expected or headers.get("sec-fetch-site") == "cross-site":
                return await reject(403)
            if self.users and "content-length" not in headers:
                return await reject(411)
            try:
                if not 0 <= int(headers.get("content-length", 0)) <= 8_388_608:
                    return await reject(413)
            except ValueError:
                return await reject(400)
            chunks = bytearray()
            while True:
                if self.desktop:
                    remaining = 15 - (perf_counter() - start)
                    if remaining <= 0:
                        return await reject(408)
                    try:
                        chunk = await asyncio.wait_for(receive(), remaining)
                    except TimeoutError:
                        return await reject(408)
                else:
                    chunk = await receive()
                if chunk["type"] == "http.disconnect":
                    return
                if len(chunks) + len(chunk.get("body",b"")) > LIMIT:
                    return await reject(413)
                chunks.extend(chunk.get("body",b""))
                if not chunk.get("more_body"):
                    break
            if "content-length" in headers and len(chunks)!=int(headers["content-length"]):
                return await reject(400)

            original_receive = receive
            delivered = False

            async def replay():
                nonlocal delivered
                if delivered:
                    return await original_receive()
                delivered = True
                return {"type":"http.request","body":bytes(chunks),"more_body":False}
            receive = replay
        scope.setdefault("state", {})["role"] = role
        handle = ACTOR.set(name)
        try:
            await self.app(scope, receive, respond)
        finally:
            ACTOR.reset(handle)
