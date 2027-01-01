"""Build the portable Python download without a compiler or third-party packages."""

from pathlib import Path

from askmirror.integration import build_archive

if __name__ == "__main__":
    target = Path(__file__).parent / "dist" / "askmirror.pyz"
    target.parent.mkdir(exist_ok=True)
    target.write_bytes(build_archive())
    print(target)
