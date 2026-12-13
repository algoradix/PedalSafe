"""Benchmark Route latency and server memory against the running app.

Usage: python -m benchmark.run [--requests 8] [--app main:app] [--real-google] [--json out.json]

Starts the real app via benchmark.server (Google stubbed unless --real-google),
waits for the home page, then plans --requests Routes over the fixed NYC
Origin/Destination pairs one after another and reports median/p95 latency
and the server's peak resident memory.
"""

import argparse
import json
import socket
import statistics
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from benchmark.places import ROUTE_PAIRS
from benchmark.server import MEMORY_PATH
from benchmark.stats import summarize_latencies

ROOT = Path(__file__).resolve().parent.parent


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _request(url, data=None, timeout=600):
    body = urllib.parse.urlencode(data).encode() if data else None
    start = time.perf_counter()
    with urllib.request.urlopen(url, data=body, timeout=timeout) as response:
        payload = response.read()
        if response.status != 200:
            raise RuntimeError(f"{url} returned HTTP {response.status}")
    return time.perf_counter() - start, payload


def _wait_until_up(base, server, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if server.poll() is not None:
            raise RuntimeError(f"benchmark server exited with code {server.returncode}")
        try:
            return _request(base + "/")
        except OSError:
            time.sleep(0.5)
    raise RuntimeError(f"benchmark server not up after {timeout}s")


def run(requests, app, real_google, home_requests, startup_timeout):
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    command = [sys.executable, "-m", "benchmark.server", "--app", app, "--port", str(port)]
    if real_google:
        command.append("--real-google")

    launched = time.perf_counter()
    server = subprocess.Popen(command, cwd=ROOT)
    try:
        _wait_until_up(base, server, startup_timeout)
        startup = time.perf_counter() - launched

        home = [_request(base + "/")[0] for _ in range(home_requests)]

        routes, page_sizes = [], []
        for i in range(requests):
            origin, destination = ROUTE_PAIRS[i % len(ROUTE_PAIRS)]
            seconds, page = _request(base + "/", {"origin": origin, "destination": destination})
            routes.append(seconds)
            page_sizes.append(len(page))
            print(f"  route {i + 1}/{requests}: {origin} -> {destination}: {seconds:.2f}s", flush=True)

        _, memory = _request(base + MEMORY_PATH)
    finally:
        server.terminate()
        server.wait(timeout=30)

    return {
        "app": app,
        "google": "real" if real_google else "stubbed",
        "startup_s": startup,
        "home_page_median_s": statistics.median(home) if home else None,
        "route_latency_s": summarize_latencies(routes),
        "route_latencies_s": routes,
        "route_page_median_bytes": statistics.median(page_sizes),
        "peak_rss_bytes": json.loads(memory)["peak_rss_bytes"],
    }


def format_report(result):
    route = result["route_latency_s"]
    home = result["home_page_median_s"]
    lines = [
        f"Google calls:          {result['google']}",
        f"Startup (to first page): {result['startup_s']:.2f} s",
        f"Home page (median):    {home:.3f} s" if home is not None else "Home page:             not measured",
        f"Route requests:        {route['count']}",
        f"Route latency median:  {route['median']:.2f} s",
        f"Route latency p95:     {route['p95']:.2f} s",
        f"Route latency min/max: {route['min']:.2f} / {route['max']:.2f} s",
        f"Route page (median):   {result['route_page_median_bytes'] / 2**20:.1f} MiB",
        f"Server peak RSS:       {result['peak_rss_bytes'] / 2**20:.0f} MiB",
    ]
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--requests", type=int, default=8, help="number of Route requests (default 8)")
    parser.add_argument("--home-requests", type=int, default=3, help="extra home page loads to time (default 3)")
    parser.add_argument("--app", default="main:app", help="WSGI app as module:attr or module:factory()")
    parser.add_argument("--real-google", action="store_true", help="call Google with GOOGLE_MAPS_API_KEY instead of the stub")
    parser.add_argument("--startup-timeout", type=float, default=600, help="seconds to wait for the app to come up")
    parser.add_argument("--json", type=Path, help="also write the raw results to this file")
    args = parser.parse_args(argv)

    result = run(args.requests, args.app, args.real_google, args.home_requests, args.startup_timeout)
    print(format_report(result))
    if args.json:
        args.json.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
