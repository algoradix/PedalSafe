"""Start the real web app for benchmarking.

Usage: python -m benchmark.server [--app benchmark.fake_geocoder:app()] [--port 8090]

By default the real app is served with a fake geocoder (see fake_geocoder.py),
so no GeoSearch calls are made; pass ``--app main:app`` to use real GeoSearch.
GET MEMORY_PATH additionally reports this process's peak resident memory.
"""

import argparse
import errno
import importlib
import io
import json
import resource
import sys
import time

MEMORY_PATH = "/__benchmark__/memory"
DEFAULT_APP = "benchmark.fake_geocoder:app()"  # the real app, with a fake geocoder


def ru_maxrss_bytes(ru_maxrss, platform=sys.platform):
    """``ru_maxrss`` is bytes on macOS and KiB on Linux."""
    return ru_maxrss if platform == "darwin" else ru_maxrss * 1024


class PatientSocketWriter(io.RawIOBase):
    """Response writer that waits out ENOBUFS instead of dropping the response.

    The pre-refactor result page is >100 MB; on macOS loopback a plain
    ``sendall`` of it intermittently fails with ENOBUFS mid-response.
    """

    def __init__(self, sock, piece=256 * 1024, retry_delay=0.01, max_wait=60):
        self._sock, self._piece, self._delay, self._max_wait = sock, piece, retry_delay, max_wait

    def writable(self):
        return True

    def write(self, data):
        view = memoryview(data)
        sent, waited = 0, 0.0
        while sent < len(view):
            try:
                sent += self._sock.send(view[sent:sent + self._piece])
                waited = 0.0
            except OSError as error:
                if error.errno != errno.ENOBUFS or waited >= self._max_wait:
                    raise
                time.sleep(self._delay)
                waited += self._delay or 0.001
        return sent


def _patient_request_handler():
    from werkzeug.serving import WSGIRequestHandler

    class PatientRequestHandler(WSGIRequestHandler):
        def setup(self):
            super().setup()
            self.wfile = PatientSocketWriter(self.connection)

    return PatientRequestHandler


def with_memory_report(app):
    """Wrap a WSGI app so MEMORY_PATH answers with peak resident memory."""

    def wrapped(environ, start_response):
        if environ.get("PATH_INFO") != MEMORY_PATH:
            return app(environ, start_response)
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
    parser.add_argument("--app", default=DEFAULT_APP, help="WSGI app as module:attr or module:factory()")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8090)
    args = parser.parse_args(argv)

    from werkzeug.serving import make_server

    app = load_app(args.app)

    server = make_server(
        args.host, args.port, with_memory_report(app), threaded=False,
        request_handler=_patient_request_handler(),
    )
    print(f"benchmark server listening on http://{args.host}:{args.port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
