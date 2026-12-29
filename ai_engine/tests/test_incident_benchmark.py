from scripts.incident_benchmark import evaluate
from backend.services import database


def test_synthetic_incidents():
    original=database.DATABASE_PATH
    result=evaluate()
    assert database.DATABASE_PATH==original
    by_name={row["case"]:row for row in result["cases"]}
    assert len(by_name)==16
    assert by_name["mixed_accounts"]["linked"]
    assert by_name["replayed_failure"]["unique_events"]==3
    assert not by_name["username_only"]["linked"]
    assert not by_name["different_local_accounts"]["linked"]
    assert not by_name["tie_at_success"]["linked"]
    assert by_name["coherent"]["linked"] and by_name["reordered"]["linked"]
    assert (result["tp"],result["fp"],result["fn"],result["tn"])==(5,1,2,8)
