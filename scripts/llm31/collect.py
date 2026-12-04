"""Collects study 31's language-model rows from the run's job logs in psalmprax/science (artifact downloads are not
reachable from the study machine) into results/study31/llm_prose.json.

    python3 collect.py <run id>
"""
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "..", "results", "study31", "llm_prose.json")


def gh(*args, tries=6):
    """a gh call, tried again on a server error (the API answered 502 now and then)"""
    for k in range(tries):
        r = subprocess.run(["gh", *args], capture_output=True, text=True)
        if r.returncode == 0:
            return r.stdout
        time.sleep(10 * (k + 1))
    raise RuntimeError(f"gh {' '.join(args)}: {r.stderr[:200]}")


def main():
    run_id = sys.argv[1]
    jobs = json.loads(gh("api", f"repos/psalmprax/science/actions/runs/{run_id}/jobs?per_page=10"))["jobs"]
    for j in jobs:
        j["databaseId"] = j["id"]
    rows, status = {}, {}
    for j in jobs:
        status[j["name"]] = (j["status"], j["conclusion"])
        if j["status"] != "completed":
            continue
        log = gh("api", f"repos/psalmprax/science/actions/jobs/{j['databaseId']}/logs")
        for line in log.splitlines():
            if "NNPS31_ROW " in line:
                r = json.loads(line.split("NNPS31_ROW ", 1)[1])
                rows[r["name"]] = r
    out = {"model": "nvidia/nemotron-3-ultra-550b-a55b", "run": f"psalmprax/science actions run {run_id}", "jobs": status,
           "rows": sorted(rows.values(), key=lambda r: r["name"])}
    json.dump(out, open(OUT, "w"), indent=1)
    print(len(rows), "rows;", sum(r["right"] for r in rows.values()), "right;", {k: v for k, v in status.items()})


if __name__ == "__main__":
    main()
