from piano.browser import snapshot, wait_for_download


def clock_and_sleep(on_tick):
    t = {"now": 0.0, "ticks": 0}

    def sleep(s):
        t["now"] += s
        t["ticks"] += 1
        on_tick(t["ticks"])

    return (lambda: t["now"]), sleep


def test_returns_new_finished_pdf(tmp_path):
    (tmp_path / "old.pdf").write_bytes(b"x")
    before = snapshot(tmp_path)

    def tick(n):
        if n == 1:
            (tmp_path / "new.pdf").write_bytes(b"")
            (tmp_path / "new.pdf.part").write_bytes(b"partial")
        if n == 3:
            (tmp_path / "new.pdf.part").unlink()
            (tmp_path / "new.pdf").write_bytes(b"%PDF-done")

    clock, sleep = clock_and_sleep(tick)
    got = wait_for_download(tmp_path, before, timeout=30, clock=clock, sleep=sleep)
    assert got == tmp_path / "new.pdf"


def test_timeout_returns_none(tmp_path):
    clock, sleep = clock_and_sleep(lambda n: None)
    assert (
        wait_for_download(tmp_path, set(), timeout=5, clock=clock, sleep=sleep) is None
    )
