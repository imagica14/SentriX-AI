from scripts.dependency_audit import check, inventory, ROOT
import datetime
import json
import pytest


def test_release_receipt():
    data=json.loads((ROOT/"results/dependency-audit.json").read_text())
    now=datetime.datetime.fromisoformat(data["utc"])
    pins=inventory()
    with pytest.raises(ValueError,match="inventory"):
        check(data,pins,now)
    data=json.loads((ROOT/"results/dependency-audit-20261228-044442.json").read_text())
    now=datetime.datetime.fromisoformat(data["utc"])
    with pytest.raises(ValueError,match="vulnerable"):
        check(data,pins,now)
    for row in data["dependencies"]:
        row["advisories"]=[]
    check(data,pins,now)
    with pytest.raises(ValueError):
        check(data,pins,now+datetime.timedelta(days=2))
    with pytest.raises(ValueError):
        check(data,{**pins,"extra":"1"},now)
    data["dependencies"][0]["skip_reason"]="unknown"
    with pytest.raises(ValueError):
        check(data,pins,now)
