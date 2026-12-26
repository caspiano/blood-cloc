"""Measure a separate end-to-end analysis using a local disposable SonarQube server."""
import json
import os
from pathlib import Path
import statistics
import subprocess
import tempfile
import time
import urllib.request

from benchmark import SIZES, populate

server = "http://127.0.0.1:19731"


def get(path):
    req = urllib.request.Request(server + path, headers={
        "Authorization": "Bearer " + os.environ["SONAR_TOKEN"]})
    with urllib.request.urlopen(req, timeout=15) as response:
        return json.load(response)


def analysis(root, key):
    start = time.monotonic()
    subprocess.run(["sonar-scanner", f"-Dsonar.host.url={server}",
                    f"-Dsonar.projectKey={key}", "-Dsonar.sources=.",
                    "-Dsonar.scm.disabled=true", "-Dsonar.sourceEncoding=UTF-8",
                    "-Dsonar.scanner.skipJreProvisioning=true"],
                   cwd=root, check=True, timeout=600)
    meta = (root / ".scannerwork/report-task.txt").read_text()
    task = dict(row.split("=", 1) for row in meta.splitlines())["ceTaskId"]
    while time.monotonic() - start < 900:
        status = get("/api/ce/task?id=" + task)["task"]["status"]
        if status == "SUCCESS":
            break
        if status not in ("PENDING", "IN_PROGRESS"):
            raise RuntimeError(status)
        time.sleep(0.25)
    else:
        raise TimeoutError(task)
    elapsed = time.monotonic() - start
    data = get(f"/api/measures/component?component={key}&metricKeys=ncloc,files")
    return elapsed, {m["metric"]: int(m["value"]) for m in data["component"]["measures"]}


if __name__ == "__main__":
    for files, blocks in SIZES:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            populate(root, files, blocks)
            runs = [analysis(root, f"bcloc-{files}") for _ in range(4)]
            assert all(m == runs[0][1] for _, m in runs)
            print("RESULT", files, statistics.median(t for t, _ in runs[1:]), runs[0][1], flush=True)
