"""Package the static site without duplicate GIF exports or local archives."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import subprocess
import tarfile
import tempfile
import zipfile
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
from zoneinfo import ZoneInfo


ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {"__pycache__", ".pytest_cache", ".ruff_cache", "releases", "node_modules", ".git"}


class References(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls: list[str] = []

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name in {"src", "href", "poster", "data-src"} and value:
                self.urls.append(value)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", default=datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y%m%d"))
    args = parser.parse_args()
    if not re.fullmatch(r"\d{8}", args.date):
        parser.error("--date must be YYYYMMDD")
    files = []
    for path in ROOT.rglob("*"):
        rel = path.relative_to(ROOT)
        if not path.is_file() or set(rel.parts) & SKIP_DIRS:
            continue
        if rel.parts[:2] == ("assets", "gifs"):
            continue
        if path.name.endswith((".zip", ".tar.gz", ".tar.zst", ".pyc")) or path.name == "preview-deployment.json":
            continue
        files.append(path)
    files.sort()
    hashes = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    references = 0
    for path in files:
        urls = []
        if path.suffix == ".html":
            html = References()
            html.feed(path.read_text())
            urls = html.urls
        elif path.suffix == ".css":
            urls = re.findall(r"url\(\s*[\"\']?([^\)\"\']+)", path.read_text())
        for url in urls:
            parts = urlsplit(url)
            if parts.scheme or parts.netloc or not parts.path:
                continue
            target = (path.parent / unquote(parts.path)).resolve()
            if not target.is_relative_to(ROOT) or str(target.relative_to(ROOT)) not in hashes:
                raise ValueError(f"Resource is missing from the package: {path.name}: {url}")
            references += 1
    manifest = json.dumps({
        "built_at": datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(),
        "root": "dist", "files": hashes,
        "local_resource_references_verified": references,
        "excluded": ["duplicate assets/gifs exports (site uses MP4)", "local archives", "caches", "releases"],
        "media_transcoded": False,
    }, indent=2).encode() + b"\n"
    stem = f"perceptive-sonic-preview-{args.date}"
    staging = ROOT / "releases"
    staging.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="package_", dir=staging) as temp:
        temp = Path(temp)
        archives = [temp / (stem + ".zip"), temp / (stem + ".tar.gz")]
        with zipfile.ZipFile(archives[0], "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            for path in files:
                archive.write(path, "dist/" + str(path.relative_to(ROOT)))
            archive.writestr("dist/package-manifest.json", manifest)
        with tarfile.open(archives[1], "w:gz", compresslevel=6) as archive:
            for path in files:
                archive.add(path, arcname="dist/" + str(path.relative_to(ROOT)), recursive=False)
            entry = tarfile.TarInfo("dist/package-manifest.json")
            entry.size = len(manifest)
            archive.addfile(entry, io.BytesIO(manifest))
        with zipfile.ZipFile(archives[0]) as archive:
            if archive.testzip() is not None:
                raise ValueError("ZIP integrity check failed")
            for name, digest in hashes.items():
                assert hashlib.sha256(archive.read("dist/" + name)).hexdigest() == digest, name
        with tarfile.open(archives[1], "r:gz") as archive:
            for name, digest in hashes.items():
                assert hashlib.sha256(archive.extractfile("dist/" + name).read()).hexdigest() == digest, name
        for path in archives:
            if path.stat().st_size >= 50_000_000:
                raise ValueError("Package exceeds 50 MB; media quality was not reduced and the old package was preserved")
        for path in archives:
            destination = ROOT / path.name
            path.replace(destination)
            assert subprocess.run(["git", "check-ignore", "--quiet", str(destination)], cwd=ROOT).returncode == 0
            print(json.dumps({"archive": str(destination), "MB": round(destination.stat().st_size / 1e6, 2),
                              "MiB": round(destination.stat().st_size / 2**20, 2), "files": len(files),
                              "resource_references": references, "media_transcoded": False}))


if __name__ == "__main__":
    main()
