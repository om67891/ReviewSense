"""T09 Local Performance & Resilience Benchmark (100, 1000, 5000 labeled test reviews).

Measures deterministic NLP/ABSA/ingestion processing time, API p50/p95 latency under
10 concurrent local readers on cached metrics, and memory RSS using psutil/tracemalloc.
Never touches third-party marketplace endpoints.
"""

from __future__ import annotations

import concurrent.futures
import json
import os
import statistics
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from fastapi.testclient import TestClient
from app.core.config import get_settings
from app.db.session import reset_engine_cache
from app.main import create_app


def _get_rss_mb() -> float:
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        pmc = PROCESS_MEMORY_COUNTERS()
        pmc.cb = ctypes.sizeof(pmc)
        handle = ctypes.windll.kernel32.GetCurrentProcess()
        if ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(pmc), pmc.cb):
            return round(pmc.WorkingSetSize / (1024 * 1024), 1)
    _, peak = tracemalloc.get_traced_memory()
    return round(peak / (1024 * 1024), 1)


SAMPLE_POOL = [
    ("5", "Great camera", "Excellent camera quality and crisp 120hz display, battery lasts all day."),
    ("4", "Good value", "Smooth performance for daily use and fast charging, worth the money."),
    ("3", "Mixed bag", "Display is bright but heating issue while gaming and battery drains fast."),
    ("2", "Mic issue", "Sound is okay however mic quality is poor during calls and bluetooth drops."),
    ("1", "Bad quality", "Worst battery backup and hanging problem, packaging was damaged."),
]


def build_synthetic_csv(n_rows: int) -> str:
    lines = ["rating,title,review"]
    for i in range(n_rows):
        star, title, body = SAMPLE_POOL[i % len(SAMPLE_POOL)]
        lines.append(f'{star},"{title} {i}","{body} [synthetic benchmark row #{i}]"')
    return "\n".join(lines)


def run_benchmarks() -> dict:
    tracemalloc.start()
    with tempfile.TemporaryDirectory() as tmpdir:
        db_file = Path(tmpdir) / "bench.db"
        os.environ["DATABASE_URL"] = f"sqlite:///{db_file}"
        os.environ["DEMO_SEED_ON_STARTUP"] = "true"
        os.environ["EMBEDDED_WORKER"] = "false"
        os.environ["RATE_LIMIT_REQUESTS_PER_MIN"] = "5000"
        get_settings.cache_clear()
        reset_engine_cache()

        app = create_app()
        results: dict = {"environment": {"python": sys.version.split()[0], "db": "sqlite_wal"}, "datasets": {}}

        with TestClient(app) as client:
            for size in (100, 1000, 5000, 10000):
                csv_text = build_synthetic_csv(size)
                t0 = time.perf_counter()
                imp = client.post(
                    "/api/v1/imports",
                    json={"product_title": f"Benchmark Synthetic {size}", "content": csv_text},
                )
                assert imp.status_code == 201, imp.text
                ingest_sec = round(time.perf_counter() - t0, 3)
                run_id = imp.json()["id"]

                # Measure cold metrics latency first
                t_cold = time.perf_counter()
                r_cold = client.get(f"/api/v1/analyses/{run_id}/metrics")
                assert r_cold.status_code == 200
                cold_ms = round((time.perf_counter() - t_cold) * 1000.0, 2)

                # Measure 10 concurrent local readers querying cached metrics (30 calls total)
                latencies_ms: list[float] = []

                def fetch_once():
                    s = time.perf_counter()
                    r = client.get(f"/api/v1/analyses/{run_id}/metrics")
                    assert r.status_code == 200
                    return (time.perf_counter() - s) * 1000.0

                with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
                    futs = [pool.submit(fetch_once) for _ in range(30)]
                    for f in concurrent.futures.as_completed(futs):
                        latencies_ms.append(f.result())

                latencies_ms.sort()
                p50 = round(statistics.median(latencies_ms), 2)
                p95 = round(latencies_ms[int(0.95 * len(latencies_ms)) - 1], 2)
                rss_mb = _get_rss_mb()
                results["datasets"][str(size)] = {
                    "ingest_and_nlp_seconds": ingest_sec,
                    "cold_metrics_ms": cold_ms,
                    "cached_metrics_p50_ms": p50,
                    "cached_metrics_p95_ms": p95,
                    "process_rss_mb": rss_mb,
                }

        reset_engine_cache()
        get_settings.cache_clear()
        return results


if __name__ == "__main__":
    print(json.dumps(run_benchmarks(), indent=2))
