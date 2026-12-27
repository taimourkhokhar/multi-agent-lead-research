"""Makes the two files for AWS in deploy/upload/. They never hold a key.

    python deploy/build.py 1        the number goes into the file name, so AWS notices a new version
"""
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).parent
ROOT = HERE.parent
WHEELS = ["--python-platform", "x86_64-manylinux_2_28", "--python-version", "3.13", "--only-binary", ":all:"]
SKIP = {"tests", "test"}
NEVER = (".env", ".db")


def pack(target: Path, folders: list[tuple[Path, str]]) -> list[str]:
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for folder, name in folders:
            for file in sorted(folder.rglob("*")):
                inside = file.relative_to(folder)
                if file.is_file() and not SKIP & set(inside.parts) and file.suffix != ".pyi":
                    entry = zipfile.ZipInfo(str(Path(name, inside).as_posix()).lstrip("./"), (2026, 1, 1, 0, 0, 0))
                    entry.compress_type, entry.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
                    archive.writestr(entry, file.read_bytes())
        return archive.namelist()


def one_page(target: Path) -> None:
    """Styles and scripts go into the page itself: a small AWS account answers only a few requests at the same time."""
    shutil.copytree(ROOT / "web", target, ignore=shutil.ignore_patterns("*.js", "*.css"))
    html = (target / "index.html").read_text(encoding="utf-8")
    for name in ("fonts.css", "style.css"):
        tag = f'<link rel="stylesheet" href="{name}">'
        assert tag in html
        html = html.replace(tag, "<style>\n" + (ROOT / "web" / name).read_text(encoding="utf-8") + "</style>")
    for name in ("shops.js", "run.js"):
        tag, script = f'<script src="{name}"></script>', (ROOT / "web" / name).read_text(encoding="utf-8")
        assert tag in html and "</script" not in script
        html = html.replace(tag, "<script>\n" + script + "</script>")
    (target / "index.html").write_text(html, encoding="utf-8")


def main() -> None:
    number, upload = sys.argv[1] if len(sys.argv) > 1 else "1", HERE / "upload"
    shutil.rmtree(upload, ignore_errors=True)
    upload.mkdir()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        libraries, page = Path(folder, "libraries"), Path(folder, "web")
        subprocess.run(["uv", "pip", "install", "-q", "--link-mode", "copy", "-r", str(HERE / "requirements.txt"), "--target", str(libraries), *WHEELS], check=True)
        shutil.copy(HERE / "handler.py", libraries / "handler.py")
        shutil.copytree(ROOT / "app", libraries / "app", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(ROOT / "world", libraries / "world", ignore=shutil.ignore_patterns("__pycache__"))
        # AWS can't save compiled files, so it would compile everything at every start. That is done here, once.
        subprocess.run(["uv", "run", "--no-project", "--python", "3.13", "python", "-m", "compileall", "-q", "-j", "0", "--invalidation-mode", "unchecked-hash", "-x", r"[\\/]tests?[\\/]", str(libraries)], check=False)
        one_page(page)
        target = upload / f"footnote-{number}.zip"
        names = pack(target, [(libraries, "."), (page, "web"), (ROOT / "licences", "licences")])
        assert not [n for n in names if n.endswith(NEVER) or n.startswith("data/")], "a private file is in the package"
        size = sum(f.stat().st_size for f in libraries.rglob("*") if f.is_file()) / 1e6
    text = (HERE / "template.yaml").read_text(encoding="utf-8").replace("Default: footnote-1.zip", f"Default: footnote-{number}.zip")
    (upload / "template.yaml").write_text(text, encoding="utf-8", newline="\n")
    print(f"{target.name}: {target.stat().st_size / 1e6:.0f} MB, {size:.0f} MB unpacked (AWS allows 250), {len(names)} files")


if __name__ == "__main__":
    main()
