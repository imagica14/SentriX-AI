from datetime import datetime, timedelta, timezone
import pytest
from backend.services import database
from backend.services.event_memory import remember, investigate
from backend.schemas.security_event import SecurityEvent


@pytest.fixture(autouse=True)
def isolate(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "isolated.db")


def sample(index, user="demo", kind="authentication_failure"):
    time = datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(minutes=index)
    return SecurityEvent(event_id=str(index), timestamp=time.isoformat(), source_type="linux",
                         log_source="auth", username=user, event_type=kind)


def test_history():
    normal = [sample(i, kind="authentication_success") for i in range(10)]
    remember(normal, approved_normal=True)
    remember([sample(40)], approved_normal=True)
    remember([sample(10, "unrelated")])
    refs = remember([sample(i) for i in range(11, 14)])
    assert remember([sample(13)]) == refs[-1:]
    result = investigate(refs[-1])
    assert result["entities"][0]["baseline_count"] == 10
    assert result["entities"][0]["novel_fields"] == ["kind"]
    assert result["findings"][0]["evidence"] == refs
    assert len(result["evidence"]) == 13
    assert not investigate(refs[0])["findings"]


def test_ambiguous_time():
    e = sample(1)
    e.timestamp = "Aug 23 10:15:01"
    assert not investigate(remember([e])[0])["time_known"]


def test_atomic():
    e = sample(2)
    e.source_type = "invalid"
    with pytest.raises(ValueError):
        remember([sample(1), e])
    with database.get_connection() as db:
        assert db.execute("SELECT count(*) FROM observations").fetchone()[0] == 0


def test_temporal_controls():
    from ai_engine.evaluation.sequence_control import fixture, windows, compare
    rows = list(fixture())
    parts = windows(reversed(rows))
    assert parts == windows(rows)
    for start, end, part in zip((0, 90, 120), (90, 120, 150), parts):
        for entity, step, features, label in part:
            assert start+4 <= step < end
            assert features == [v for e, t, v in rows if e == entity and step-4 <= t < step]
    with pytest.raises(ValueError):
        windows(rows + rows[:1])
    assert compare()["sizes"] == [688, 208, 208]


def test_backup_and_inventory(tmp_path):
    from pathlib import Path
    import sqlite3
    from ops.backup import snapshot
    from ops.staging import verify
    verify(Path("ai_engine/saved_models/models"))
    with pytest.raises(RuntimeError):
        verify(tmp_path)
    remember([sample(1)])
    target = tmp_path / "backup.db"
    snapshot(database.DATABASE_PATH, target)
    with sqlite3.connect(target) as db:
        assert db.execute("SELECT count(*) FROM observations").fetchone()[0] == 1
    with pytest.raises(FileExistsError):
        snapshot(database.DATABASE_PATH, target)


def test_provision_only_approved_files(tmp_path):
    from pathlib import Path
    from ops.runtime_source import provision
    clean = tmp_path / "clean"
    provision(Path.cwd(), clean)
    assert len([p for p in clean.rglob("*") if p.is_file()]) == 5
    provision(Path.cwd(), clean)
    (clean / "requirements.txt").write_text("local work")
    with pytest.raises(ValueError):
        provision(Path.cwd(), clean)
    assert (clean / "requirements.txt").read_text() == "local work"
