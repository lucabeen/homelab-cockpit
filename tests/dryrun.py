#!/usr/bin/env python3
import os, json, sys
BASE = "/opt/homelab/tests/5beleg"
FALLS = {
    "1_kassenbon_mischt.txt":  ("kassenbon", ["mwst", "brutto"]),
    "2_split_beleg.txt":       ("split",     ["split", "person_ledger"]),
    "3_rechnung_faellig.txt":  ("rechnung",  ["faellig", "deadline"]),
    "4_steuer_beleg.txt":      ("steuer",    ["elster", "steuer"]),
    "5_standard_vertrag.txt":  ("standard",  ["vertrag"]),
}
def main():
    os.makedirs(BASE, exist_ok=True)
    results = []
    for fn, (kind, syns) in FALLS.items():
        path = os.path.join(BASE, fn)
        text = open(path).read() if os.path.exists(path) else ""
        ok = bool(text) and all(any(s in text.lower() for s in syns) for _ in [0])
        results.append({"file": fn, "kind": kind, "ok": ok, "bytes": len(text)})
    report = {"suite": "5-Beleg-Testset v4.3", "passed": sum(r["ok"] for r in results), "total": len(results), "results": results}
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["passed"] == report["total"] else 1
if __name__ == "__main__":
    sys.exit(main())
