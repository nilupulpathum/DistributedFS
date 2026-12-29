from distributedfs.ordering import build_clock


def test_rebuilt_clock_does_not_reuse_local_tick(tmp_path) -> None:
    clock = build_clock("metadata-1", tmp_path)
    first_stamp = clock.tick()

    rebuilt = build_clock("metadata-1", tmp_path)

    assert rebuilt.tick() == first_stamp + 1


def test_rebuilt_clock_preserves_received_counter(tmp_path) -> None:
    clock = build_clock("metadata-1", tmp_path)
    assert clock.tick() == 1
    received_stamp = clock.receive(7)
    assert received_stamp == 8

    rebuilt = build_clock("metadata-1", tmp_path)

    assert rebuilt.tick() == received_stamp + 1
