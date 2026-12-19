"""Collects study 35's rows from a run's job logs in psalmprax/science (the logs are read through GitHub's API) into
one JSON file: the NNPS35_ROW lines, the NNPS35_CODE lines (the model's code, decompressed), each job's status, and
each shard's start and end lines.

    python3 collect35.py <run id> <out.json>
"""
import base64
import json
import subprocess
import sys
import time
import zlib

REPO = "psalmprax/science"


def gh(*args, tries=6):
    """a gh call, tried again on a server error"""
    for k in range(tries):
        r = subprocess.run(["gh", *args], capture_output=True, text=True)
        if r.returncode == 0:
            return r.stdout
        time.sleep(10 * (k + 1))
    raise RuntimeError(f"gh {' '.join(args)}: {r.stderr[:200]}")


def parse_log(text, rows, codes, marks):
    for line in text.splitlines():
        for tag in ("NNPS35_ROW ", "NNPS35_CODE ", "NNPS35_START ", "NNPS35_DONE "):
            if tag in line:
                obj = json.loads(line.split(tag, 1)[1])
                if tag == "NNPS35_ROW ":
                    rows[obj["name"]] = obj
                elif tag == "NNPS35_CODE ":
                    codes.setdefault(obj["name"], {})[str(obj["i"])] = zlib.decompress(base64.b64decode(obj["z"])).decode("utf-8")
                else:
                    marks.append({"tag": tag.strip(), **obj})
                break


def main():
    run_id, out = sys.argv[1], sys.argv[2]
    run = json.loads(gh("api", f"repos/{REPO}/actions/runs/{run_id}"))
    jobs = json.loads(gh("api", f"repos/{REPO}/actions/runs/{run_id}/jobs?per_page=20"))["jobs"]
    rows, codes, marks, status = {}, {}, [], {}
    for j in jobs:
        status[j["name"]] = [j["status"], j["conclusion"]]
        if j["status"] != "completed":
            continue
        parse_log(gh("api", f"repos/{REPO}/actions/jobs/{j['id']}/logs"), rows, codes, marks)
    doc = {"run": f"{REPO} actions run {run_id}", "branch": run.get("head_branch"), "commit": run.get("head_sha"),
           "workflow": run.get("name"), "jobs": status, "marks": marks,
           "rows": sorted(rows.values(), key=lambda r: (r.get("set") or "", r["name"])), "codes": codes}
    with open(out, "w") as f:
        json.dump(doc, f, indent=1)
    print(len(rows), "rows;", sum(len(v) for v in codes.values()), "proposals with code;", status)


if __name__ == "__main__":
    main()
