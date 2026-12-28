"""Synthetic-only loopback entry point. No model loader or prediction route."""
from pathlib import Path
import os
from tempfile import TemporaryDirectory


def build(folder):
    if os.getenv("SENTRIX_MODE","local") != "local":
        raise RuntimeError("The public replay must only run locally")
    os.environ.pop("SENTRIX_FEED", None)
    from fastapi import FastAPI
    from backend.access import Guard
    from backend.services import database
    from backend.routers import console, incidents, evidence, preview, casebook
    from scripts.replay_console import seed
    database.DATABASE_PATH = Path(folder)/"synthetic.db"
    app = FastAPI(openapi_url=None)
    app.add_middleware(Guard)
    app.state.replay_only = True
    for module in [console, incidents, evidence, preview, casebook]:
        app.include_router(module.router)
    return seed(app)


if __name__ == "__main__":
    import argparse
    from scripts.demo_start import start
    parser = argparse.ArgumentParser(description="Start a temporary synthetic SentriX console.")
    parser.add_argument("--open", action="store_true", help="Open the dashboard even when output is redirected")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="sentrix-public-") as folder:
        print("Synthetic demo only · http://127.0.0.1:8766/console")
        start(build(folder), 8766, browser=args.open)
