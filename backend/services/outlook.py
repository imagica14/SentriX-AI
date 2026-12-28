"""Observed next-event frequencies, strictly earlier events for the same entity."""
from collections import Counter
from contextlib import closing
from backend.services.database import get_connection

MIN_PAIRS = 10


def outlook(ref):
    with closing(get_connection()) as db:
        current=db.execute("SELECT * FROM observations WHERE ref=?",(ref,)).fetchone()
        if not current or current["observed"] is None or not current["kind"]:
            return dict(available=False,reason="No ordered anchor event.")
        for category in ("username","hostname","source_ip"):
            entity=db.execute("SELECT identity FROM observation_entities WHERE ref=? AND category=?",
                              (ref,category)).fetchone()
            if not entity:
                continue
            rows=db.execute("""SELECT o.observed,o.kind,o.ref FROM observations o
                JOIN observation_entities e USING(ref) WHERE e.identity=? AND e.category=?
                AND o.observed>=? AND o.observed<? ORDER BY o.observed DESC LIMIT 1001""",
                (entity[0],category,current["observed"]-30*86400,current["observed"])).fetchall()
            if len(rows)>1000:
                continue
            rows.reverse()
            times=Counter(row["observed"] for row in rows)
            pairs=[(a,b) for a,b in zip(rows,rows[1:])
                   if a["kind"]==current["kind"] and b["kind"] and
                   times[a["observed"]]==times[b["observed"]]==1 and
                   0<b["observed"]-a["observed"]<=900]
            if len(pairs)<MIN_PAIRS:
                continue
            counts=Counter(b["kind"] for a,b in pairs)
            return dict(available=True,anchor=ref,entity_type=category,observations=len(pairs),
                        frequencies={kind:n/len(pairs) for kind,n in counts.most_common()},
                        support=[[a["ref"],b["ref"]] for a,b in pairs[-10:]],
                        scope="Past adjacent events within 15 minutes. No estimate of attacker intent.")
    return dict(available=False,reason="Fewer than ten eligible prior pairs or incomplete time history.")
