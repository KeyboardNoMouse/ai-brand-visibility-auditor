"""Score two matching policies on a small, deliberately difficult hand-written fixture."""

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.panel import matches  # noqa: E402


def evaluate(rows, predict):
    tp = fp = tn = fn = 0
    mistakes = []
    for row in rows:
        y = row["expected"] == "1"
        pred = predict(row["target"], row["suggestion"])
        tp += int(pred and y)
        fp += int(pred and not y)
        tn += int(not pred and not y)
        fn += int(not pred and y)
        if pred != y:
            mistakes.append(row)
    return dict(
        cases=len(rows),
        tp=tp,
        fp=fp,
        tn=tn,
        fn=fn,
        precision=round(tp / max(1, tp + fp), 4),
        recall=round(tp / max(1, tp + fn), 4),
        f1=round(2 * tp / max(1, 2 * tp + fp + fn), 4),
        mistakes=mistakes,
    )


if __name__ == "__main__":
    with (ROOT / "data" / "mentions.csv").open() as handle:
        rows = list(csv.DictReader(handle))
    results = {
        "substring": evaluate(rows, lambda b, s: b.casefold() in s.casefold()),
        "normalized": evaluate(rows, lambda b, s: matches(b, [s])),
    }
    output = json.dumps(results, indent=2) + "\n"
    path = ROOT / "data" / "evaluation.json"
    if "--check" in sys.argv:
        if path.read_text() != output:
            sys.exit("Evaluation changed. Inspect the error list before updating the fixture.")
    else:
        path.write_text(output)
    for name, r in results.items():
        print(name, {k: v for k, v in r.items() if k != "mistakes"})
