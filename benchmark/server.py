"""Start the real web app for benchmarking.

Usage: python -m benchmark.server [--app main:app] [--port 8090] [--real-google]

The app is served unmodified, with two additions:
- Google calls are stubbed on ``googlemaps.Client`` (see fake_google.py),
  unless --real-google is given, which uses GOOGLE_MAPS_API_KEY as usual.
- GET MEMORY_PATH reports this process's peak resident memory.
"""

import argparse
import importlib
import json
import os
import resource
import sys

MEMORY_PATH = "/__benchmark__/memory"
FAKE_GOOGLE_KEY = "AIza" + "BenchmarkStubKeyNotARealKey00000000"  # passes googlemaps' format check


def ru_maxrss_bytes(ru_maxrss, platform=sys.platform):
    """``ru_maxrss`` is bytes on macOS and KiB on Linux."""
    return ru_maxrss if platform == "darwin" else ru_maxrss * 1024


def _in_chunks(body, size=1 << 20):
    """Re-yield a WSGI body in pieces of at most ``size`` bytes.

    The pre-refactor result page is >100 MB; written in one ``sendall`` it can
    fail on macOS with ENOBUFS.
    """
    try:
        for data in body:
            for start in range(0, len(data), size):
                yield data[start:start + size]
    finally:
        if hasattr(body, "close"):
            body.close()


def with_memory_report(app):
    """Wrap a WSGI app so MEMORY_PATH answers with peak resident memory."""

    def wrapped(environ, start_response):
        if environ.get("PATH_INFO") != MEMORY_PATH:
            return _in_chunks(app(environ, start_response))
        peak = ru_maxrss_bytes(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        body = json.dumps({"peak_rss_bytes": peak}).encode()
        start_response("200 OK", [("Content-Type", "application/json"), ("Content-Length", str(len(body)))])
        return [body]

    return wrapped


def load_app(target):
    """Load ``module:attr``, or ``module:factory()`` to call an app factory."""
    module_name, _, attr = target.partition(":")
    call = attr.endswith("()")
    app = getattr(importlib.import_module(module_name), attr.removesuffix("()"))
    return app() if call else app


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--app", default="main:app", help="WSGI app as module:attr or module:factory()")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8090)
    parser.add_argument("--real-google", action="store_true", help="call Google with GOOGLE_MAPS_API_KEY instead of the stub")
    args = parser.parse_args(argv)

    from werkzeug.serving import make_server

    if args.real_google:
        app = load_app(args.app)
    else:
        from benchmark.fake_google import stubbed_google

        os.environ["GOOGLE_MAPS_API_KEY"] = FAKE_GOOGLE_KEY  # never the real key when stubbed
        stub = stubbed_google()
        stub.__enter__()  # for the life of the server
        app = load_app(args.app)

    server = make_server(args.host, args.port, with_memory_report(app), threaded=False)
    print(f"benchmark server listening on http://{args.host}:{args.port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
