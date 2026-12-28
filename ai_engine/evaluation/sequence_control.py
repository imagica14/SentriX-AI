"""Synthetic temporal plumbing check only. No attacker progression labels."""
from collections import defaultdict
import json
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix


def fixture(seed=42):
    rng = np.random.default_rng(seed)
    for user in range(8):
        values = []
        for step in range(150):
            # Artificial dependence on the last two sign-in outcomes.
            probability = .85 if len(values) >= 2 and values[-2:] == [1, 0] else .15
            values.append(int(rng.random() < probability))
            yield (f"synthetic-{user}", step, values[-1])


def windows(events, cuts=(90, 120), width=4):
    if width < 1 or cuts[0] >= cuts[1]:
        raise ValueError("Invalid temporal controls")
    groups = defaultdict(dict)
    for entity, time, value in events:
        if not entity or not np.isfinite(time) or value not in (0, 1):
            raise ValueError("Invalid event")
        split = int(time >= cuts[0]) + int(time >= cuts[1])
        group = groups[split, entity]
        if time in group:
            raise ValueError("Ambiguous ordering")
        group[time] = value
    result = [[], [], []]
    for (split, entity), group in sorted(groups.items()):
        order = sorted(group)
        for i in range(width, len(order)):
            result[split].append((entity, order[i], [group[k] for k in order[i-width:i]], group[order[i]]))
    return result


def compare():
    parts = windows(fixture())
    output = dict(scope="Synthetic next sign-in failure only", sizes=list(map(len, parts)))
    for name in ("last", "count", "ordered"):
        model = LogisticRegression()
        output[name] = {}
        for split, rows in zip(("train", "validation", "test"), parts):
            x = np.array([r[2] for r in rows])
            y = np.array([r[3] for r in rows])
            if name == "last":
                x = x[:, -1:]
            elif name == "count":
                x = x.sum(axis=1, keepdims=True)
            if split == "train":
                model.fit(x, y)
                continue
            pred = model.predict(x)
            output[name][split] = dict(matrix=confusion_matrix(y, pred).tolist(),
                                       metrics=classification_report(y, pred, output_dict=True, zero_division=0))
    return output


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
