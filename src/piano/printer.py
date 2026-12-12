import shutil
import subprocess


class PrintError(Exception):
    pass


def send(
    path,
    copies: int = 1,
    duplex: bool = False,
    twoup: bool = False,
    run=subprocess.run,
    which=shutil.which,
) -> str:
    if which("lp") is None:
        raise PrintError(f"CUPS is not installed (lp not found). Prepared PDF: {path}")
    # Landscape 2-up sheets flip on the short edge.
    sides = (
        ("two-sided-short-edge" if twoup else "two-sided-long-edge")
        if duplex
        else "one-sided"
    )
    result = run(
        ["lp", "-n", str(copies), "-o", f"sides={sides}", str(path)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        status = run(["lpstat", "-p", "-d"], capture_output=True, text=True)
        raise PrintError(
            f"{result.stderr.strip()}\n{status.stdout}{status.stderr}".strip()
        )
    return result.stdout.strip()
