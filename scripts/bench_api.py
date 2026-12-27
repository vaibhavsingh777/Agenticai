"""Launch an isolated loopback worker and time real, sequential HTTP requests."""
import argparse
import json
import math
import platform
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import psutil

from scripts.eval_retrieval import digest

PROMPTS = {
    "TEACH_ME": "Explain expected value for a fair die in two short sentences.",
    "EVALUATE_ME": "The expected value of a fair die is 3.5 because each face has equal probability.",
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeats", type=int, default=5)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("Use at least one repeat")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    start = time.perf_counter()
    worker = subprocess.Popen([sys.executable, "-m", "uvicorn", "service.api:app",
                               "--port", str(port), "--no-access-log"])
    try:
        process = psutil.Process(worker.pid)
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=300) as client:
            for _ in range(240):
                if worker.poll() is not None:
                    raise RuntimeError("API startup failed")
                try:
                    config = client.get("/ready").raise_for_status().json()
                    break
                except httpx.ConnectError:
                    time.sleep(.5)
            else:
                raise TimeoutError("Worker did not start")
            report = dict(config=config, platform=platform.platform(), python=platform.python_version(),
                          index_sha256=digest(Path("data/db/index.faiss")),
                          ready_s=time.perf_counter() - start, rss_ready=process.memory_info().rss,
                          prompts=PROMPTS, routes={})
            for intent, prompt in PROMPTS.items():
                samples = []
                for _ in range(args.repeats + 1):
                    start = time.perf_counter()
                    result = client.post("/chat", json={"message": prompt}).raise_for_status().json()
                    samples.append(time.perf_counter() - start)
                    if result["intent"] != intent or not result["reply"].strip():
                        raise RuntimeError(f"Unexpected response on {intent}")
                warm = sorted(samples[1:])
                report["routes"][intent] = dict(first_s=samples[0], warm_s=samples[1:],
                    p50_s=warm[math.ceil(.5 * len(warm))-1], p95_s=warm[math.ceil(.95 * len(warm))-1],
                    rss_after=process.memory_info().rss)
                print(intent, report["routes"][intent], flush=True)
            assert "tutor_requests_total" in client.get("/metrics").text
            dest = Path(__file__).resolve().parents[1] / "runs/api-benchmark.json"
            dest.parent.mkdir(exist_ok=True)
            dest.write_text(json.dumps(report, indent=2) + "\n")
    finally:
        worker.terminate()
        try:
            worker.wait(timeout=10)
        except subprocess.TimeoutExpired:
            worker.kill()
            worker.wait()


if __name__ == "__main__":
    main()
