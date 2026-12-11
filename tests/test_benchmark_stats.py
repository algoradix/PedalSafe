from benchmark.stats import summarize_latencies


def test_latency_summary_reports_median_and_p95():
    latencies = [float(n) for n in range(20, 0, -1)]  # 20..1 s, unsorted on purpose
    summary = summarize_latencies(latencies)
    assert summary["count"] == 20
    assert summary["median"] == 10.5
    assert summary["p95"] == 19.0  # nearest-rank: 19th of 20
    assert summary["min"] == 1.0
    assert summary["max"] == 20.0


def test_p95_of_a_small_sample_is_its_slowest_request():
    assert summarize_latencies([3.0, 1.0, 2.0])["p95"] == 3.0
