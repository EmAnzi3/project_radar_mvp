"""Download OpenCUP directly or from an explicitly selected GitHub release."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

REPO = "EmAnzi3/project_radar_mvp"
SOURCE_URL = "https://www.opencup.gov.it/portale/documents/21195/299152/OpendataComplessivo.zip/e2ed40f1-54ef-9a36-6d49-a1349175e500"
BASE = f"https://github.com/{REPO}/releases/download/"
MANIFEST = re.compile(re.escape(BASE) + r"opencup-raw-\d{8}T\d{6}Z/manifest\.json\Z")
BLOCK = 8 * 1024**2
PART = 1024**3


def check_zip(path):
    with zipfile.ZipFile(path) as archive:
        if not any(n.lower().endswith(".csv") for n in archive.namelist()):
            raise ValueError("OpenCUP ZIP has no CSV files")


def fetch(url, path, *, ipv4=False):
    cmd = ["curl", "--fail", "--location", "--silent", "--show-error",
           "--connect-timeout", "25", "--speed-limit", "1024", "--speed-time", "90",
           "--max-time", "7200", "--retry", "1", "--retry-delay", "5",
           "--output", str(path)]
    if ipv4:
        cmd.append("--ipv4")
    subprocess.run([*cmd, "--", url], check=True)


def download_opencup(url, target):
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        tmp = Path(tmp)
        partial = tmp / "opencup.zip"
        if MANIFEST.fullmatch(url):
            print(f"[OpenCUP] Explicit release mirror: {url}", flush=True)
            manifest_path = tmp / "manifest.json"
            fetch(url, manifest_path)
            if manifest_path.stat().st_size > 65536:
                raise ValueError("Manifest too large")
            m = json.loads(manifest_path.read_text(encoding="utf-8"))
            parts = m["parts"]
            if (m.get("schema") != 1 or m.get("source_url") != SOURCE_URL
                    or not isinstance(parts, list) or not 1 <= len(parts) <= 32
                    or not re.fullmatch(r"[0-9a-f]{64}", m["sha256"])):
                raise ValueError("Invalid OpenCUP manifest")
            digest = hashlib.sha256()
            size = 0
            with partial.open("wb") as out:
                for i, part in enumerate(parts, 1):
                    name = f"opencup.part{i:03d}"
                    if part != name:
                        raise ValueError("Unexpected part name or order")
                    p = tmp / name
                    print(f"[OpenCUP] Downloading {name}", flush=True)
                    fetch(url.rsplit("/", 1)[0] + "/" + name, p)
                    with p.open("rb") as src:
                        while block := src.read(BLOCK):
                            digest.update(block)
                            size += len(block)
                            out.write(block)
                    p.unlink()
            if size != m["size"] or digest.hexdigest() != m["sha256"]:
                raise ValueError("OpenCUP mirror size/SHA-256 mismatch")
            print(f"[OpenCUP] Mirror verified: SHA-256={digest.hexdigest()}", flush=True)
        else:
            print(f"[OpenCUP] Direct download: {url}", flush=True)
            try:
                fetch(url, partial, ipv4=True)
            except subprocess.CalledProcessError:
                partial.unlink(missing_ok=True)
                print("[OpenCUP] IPv4 failed; retrying default network path", flush=True)
                fetch(url, partial)
        check_zip(partial)
        partial.replace(target)
    return target


def split_archive(source, directory, part_size=PART):
    check_zip(source)
    digest = hashlib.sha256()
    size = 0
    parts = []
    with Path(source).open("rb") as src:
        while first := src.read(min(BLOCK, part_size)):
            name = f"opencup.part{len(parts)+1:03d}"
            parts.append(name)
            remaining = part_size
            with (directory / name).open("wb") as out:
                block = first
                while block:
                    out.write(block)
                    digest.update(block)
                    size += len(block)
                    remaining -= len(block)
                    if not remaining:
                        break
                    block = src.read(min(BLOCK, remaining))
    m = {"schema": 1, "source_url": SOURCE_URL, "size": size,
         "sha256": digest.hexdigest(), "parts": parts}
    (directory / "manifest.json").write_text(json.dumps(m, indent=2), encoding="utf-8")
    return m


def publish(source, run):
    gh = shutil.which("gh")
    if not gh:
        raise SystemExit("Install GitHub CLI (gh) and authenticate with gh auth login")
    subprocess.run([gh, "auth", "status"], check=True)
    tag = datetime.now(timezone.utc).strftime("opencup-raw-%Y%m%dT%H%M%SZ")
    with tempfile.TemporaryDirectory(prefix="opencup-release-") as temp:
        directory = Path(temp)
        m = split_archive(source, directory)
        if len(m["parts"]) > 32:
            raise ValueError("Too many parts")
        print(f"[OpenCUP] {m['size']} bytes; SHA-256={m['sha256']}", flush=True)
        assets = [str(directory / n) for n in [*m["parts"], "manifest.json"]]
        subprocess.run([gh, "release", "create", tag, *assets, "--repo", REPO,
                        "--target", "master", "--draft", "--title", tag,
                        "--notes", f"OpenCUP archive supplied by operator. Source: {SOURCE_URL}\nSHA-256: {m['sha256']}"], check=True)
        subprocess.run([gh, "release", "edit", tag, "--repo", REPO, "--draft=false", "--latest=false"], check=True)
    url = f"{BASE}{tag}/manifest.json"
    print(f"OpenCUP URL override: {url}", flush=True)
    if run:
        subprocess.run([gh, "workflow", "run", "build_opencup.yml", "--repo", REPO,
                        "--ref", "master", "-f", f"opencup_url={url}",
                        "-f", "commit_outputs=true"], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--run", action="store_true", help="Dispatch radar build after release upload")
    args = parser.parse_args()
    publish(args.archive, args.run)
