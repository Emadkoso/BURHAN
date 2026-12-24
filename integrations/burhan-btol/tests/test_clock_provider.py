from btol.clock_provider import ClockProvider

def test_no_external_tsa_is_explicitly_untrusted():
    reading = ClockProvider().now()
    assert reading.trusted is False
    assert reading.timestamp_utc is None
    assert reading.monotonic_ns > 0

def test_external_timestamp_is_marked_trusted():
    reading = ClockProvider(lambda: "2030-01-01T00:00:00Z").now()
    assert reading.trusted is True
    assert reading.timestamp_utc == "2030-01-01T00:00:00Z"
