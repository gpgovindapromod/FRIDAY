import statistics
import sys
import time
import httpx

BASE_URL = "http://127.0.0.1:8080"
PROMPTS = [
    "What time is it?",
    "Tell me a joke",
    "Calculate 24 * 15",
    "What is your name",
    "Help",
    "Tell me a fact",
] * 5


def main():
    with httpx.Client(timeout=15.0) as client:
        try:
            health = client.get(f"{BASE_URL}/api/health")
            if health.status_code != 200:
                print(f"Backend returned HTTP {health.status_code} on /api/health.")
                sys.exit(1)
        except Exception:
            print(f"Backend is NOT reachable at {BASE_URL}.")
            print("Start it first from C:\\Users\\HP\\python\\minor:")
            print("  .\\backend\\.venv\\Scripts\\python.exe -m backend.main")
            sys.exit(1)

        latencies = []
        errors = 0
        for prompt in PROMPTS:
            t0 = time.perf_counter()
            try:
                res = client.post(f"{BASE_URL}/api/process_command", json={"command": prompt})
                elapsed_ms = (time.perf_counter() - t0) * 1000
                if res.status_code == 200:
                    latencies.append(elapsed_ms)
                else:
                    errors += 1
            except Exception:
                errors += 1

    print(f"Total: {len(PROMPTS)} | Success: {len(latencies)} | Failed: {errors}")
    if latencies:
        latencies.sort()
        n = len(latencies)
        print(
            f"Avg: {statistics.mean(latencies):.2f} ms | "
            f"P50: {latencies[n // 2]:.2f} ms | "
            f"P90: {latencies[int(n * 0.9)]:.2f} ms | "
            f"P95: {latencies[int(n * 0.95)]:.2f} ms"
        )


if __name__ == "__main__":
    main()
