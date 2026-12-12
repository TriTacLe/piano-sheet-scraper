from piano.library import add, surname, target


def test_surname():
    assert surname("Chopin, Frédéric") == "Chopin"
    assert surname("F. F. Chopin") == "Chopin"
    assert surname("") == "Unknown"


def test_target_layout_and_uniqueness(tmp_path):
    p = target(tmp_path, "F. F. Chopin", "Nocturne Op. 9/2", "score", "mutopia")
    assert (
        p
        == tmp_path
        / "Chopin"
        / "Nocturne Op. 9_2"
        / "Nocturne Op. 9_2 [score] [mutopia].pdf"
    )
    p.write_bytes(b"x")
    assert target(
        tmp_path, "F. F. Chopin", "Nocturne Op. 9/2", "score", "mutopia"
    ).name.endswith("(2).pdf")


def test_add_copies(tmp_path):
    src = tmp_path / "in.pdf"
    src.write_bytes(b"%PDF")
    out = add(tmp_path / "lib", src, "Satie, Erik", "Gymnopedie 1")
    assert out.read_bytes() == b"%PDF"
    assert out.name == "Gymnopedie 1 [score] [import].pdf"


def test_long_non_ascii_title_fits_in_bytes(tmp_path):
    p = target(tmp_path, "Dvořák, Antonín", "ø" * 200, "score", "mutopia")
    assert len(p.name.encode()) <= 255
    assert len(p.parent.name.encode()) == 80
    p.write_bytes(b"x")
