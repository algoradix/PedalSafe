import errno

from werkzeug.test import Client
from werkzeug.wrappers import Response

from benchmark.server import MEMORY_PATH, PatientSocketWriter, ru_maxrss_bytes, with_memory_report


def hello_app(environ, start_response):
    return Response("hello from the app")(environ, start_response)


def test_memory_report_gives_server_peak_resident_memory():
    client = Client(with_memory_report(hello_app))
    report = client.get(MEMORY_PATH).get_json()
    assert report["peak_rss_bytes"] > 5 * 1024 * 1024  # any Python process is bigger than 5 MB


def test_other_requests_reach_the_app():
    client = Client(with_memory_report(hello_app))
    assert client.get("/").get_data(as_text=True) == "hello from the app"


class CongestedSocket:
    """Accepts at most 1000 bytes per send and is out of buffer space every other call."""

    def __init__(self):
        self.received = b""
        self.calls = 0

    def send(self, data):
        self.calls += 1
        if self.calls % 2:
            raise OSError(errno.ENOBUFS, "No buffer space available")
        self.received += bytes(data[:1000])
        return min(len(data), 1000)


def test_large_responses_survive_a_congested_socket():
    sock = CongestedSocket()
    body = bytes(range(256)) * 40  # 10 KB
    assert PatientSocketWriter(sock, retry_delay=0).write(body) == len(body)
    assert sock.received == body


def test_peak_rss_is_reported_in_kibibytes_on_linux_and_bytes_on_macos():
    assert ru_maxrss_bytes(1024, platform="linux") == 1024 * 1024
    assert ru_maxrss_bytes(1024, platform="darwin") == 1024
