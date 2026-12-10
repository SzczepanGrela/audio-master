import argparse
import hashlib
import re
import subprocess
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
PACKAGE_PATHS = (
    "LICENSE",
    "README.md",
    "main_gui.py",
    "requirements-release.txt",
    "docs/audiomaster.png",
    "audio",
    "config",
    "ffmpeg",
    "iomanager",
    "processing",
    "widgets",
)


def build(version: str, output: Path) -> None:
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("Provide a version of the form v1.2.3.")

    output = output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    name = f"AudioMaster-{version}"
    archive = output / f"{name}.zip"
    subprocess.run(
        [
            "git", "archive", "--format=zip", "-0", f"--prefix={name}/",
            f"--output={archive}", "HEAD", "--", *PACKAGE_PATHS,
        ],
        cwd=PROJECT, check=True,
    )
    checksum = hashlib.sha256(archive.read_bytes()).hexdigest()
    (output / "SHA256SUMS").write_bytes(f"{checksum}  {archive.name}\n".encode("ascii"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Package the current AudioMaster commit.")
    parser.add_argument("version")
    parser.add_argument("--out", type=Path, default=PROJECT / "dist")
    args = parser.parse_args()
    build(args.version, args.out)
