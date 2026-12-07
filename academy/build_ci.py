"""CI helper: render the next unbuilt lesson, host the two MP4s temporarily, write academy/status/<id>.json.

The YouTube upload itself is triggered separately (Make scenario), so no webhook or key lives in this repo.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _verify(url: str, size: int) -> bool:
    """The host must serve the exact file bytes (not an HTML download page)."""
    r = subprocess.run(["curl", "-sSL", "-A", "Mozilla/5.0", "-o", "/tmp/_dl_check", "-w", "%{http_code} %{content_type}", url],
                       capture_output=True, text=True)
    ok = r.returncode == 0 and r.stdout.startswith("200") and Path("/tmp/_dl_check").exists() \
        and Path("/tmp/_dl_check").stat().st_size == size
    print(f"  verify {url}: {r.stdout.strip()} ok={ok}", flush=True)
    return ok


def _gh_release(path: Path) -> str:
    """Upload as a GitHub release asset (works as a public URL only if the repo is public)."""
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if not repo or not os.environ.get("GH_TOKEN"):
        return ""
    tag = "academy-media"
    subprocess.run(["gh", "release", "view", tag, "-R", repo], capture_output=True) .returncode == 0 or \
        subprocess.run(["gh", "release", "create", tag, "-R", repo, "--prerelease", "-t", "Academy media (temporary)", "-n", "Temporary video files for YouTube uploads."], capture_output=True)
    name = f"{path.stem}-{int(time.time())}{path.suffix}"
    tmp = Path("/tmp") / name; tmp.write_bytes(path.read_bytes())
    r = subprocess.run(["gh", "release", "upload", tag, str(tmp), "-R", repo, "--clobber"], capture_output=True, text=True)
    print(f"  github-release: rc={r.returncode} err={r.stderr.strip()[:150]!r}", flush=True)
    return f"https://github.com/{repo}/releases/download/{tag}/{name}" if r.returncode == 0 else ""


def _first_url(text: str) -> str:
    m = re.search(r"https://[^\s\"'<>]+", text or "")
    return m.group(0) if m else ""


def upload(path: Path) -> str:
    """Public hosting so the YouTube uploader can download the file. Several hosts, each verified byte-for-byte."""
    size = path.stat().st_size
    u = _gh_release(path)
    if u and _verify(u, size):
        return u
    hosts = [
        ("uguu", ["curl", "-sS", "-F", f"files[]=@{path}", "https://uguu.se/upload?output=text"], 3),
        ("tmpfiles", ["curl", "-sS", "-F", f"file=@{path}", "https://tmpfiles.org/api/v1/upload"], 2),
        ("bashupload", ["curl", "-sS", "-T", str(path), f"https://bashupload.com/{path.name}"], 2),
        ("temp.sh", ["curl", "-sS", "-F", f"file=@{path}", "https://temp.sh/upload"], 2),
        ("catbox", ["curl", "-sS", "-F", "reqtype=fileupload", "-F", f"fileToUpload=@{path}", "https://catbox.moe/user/api.php"], 1),
        ("litterbox", ["curl", "-sS", "-F", "reqtype=fileupload", "-F", "time=72h", "-F", f"fileToUpload=@{path}",
                       "https://litterbox.catbox.moe/resources/internals/api.php"], 1),
    ]
    for name, cmd, tries in hosts:
        for attempt in range(tries):
            r = subprocess.run(cmd, capture_output=True, text=True)
            out = r.stdout.strip()
            url = ""
            if name == "tmpfiles":
                try:
                    url = json.loads(out)["data"]["url"].replace("http://", "https://").replace("tmpfiles.org/", "tmpfiles.org/dl/")
                except Exception:
                    url = ""
            else:
                url = _first_url(out)
            print(f"  {name}: rc={r.returncode} url={url[:90]!r} out={out[:100]!r} err={r.stderr.strip()[:120]!r}", flush=True)
            if url and _verify(url, size):
                return url
            time.sleep(10)
    raise RuntimeError(f"upload failed for {path.name}")


def main():
    want = sys.argv[1] if len(sys.argv) > 1 else ""
    eps = sorted(p.stem for p in (ROOT / "episodes").glob("ep*.json"))
    todo = [e for e in eps if not (ROOT / "status" / f"{e}.json").exists()]
    if want:
        todo = [want] if want in eps else []
    # thumbnails for lessons already built (and for any new build below)
    for st in sorted((ROOT / "status").glob("ep*.json")):
        d = json.loads(st.read_text())
        if d.get("thumb_url") or not (ROOT / "episodes" / f"{st.stem}.json").exists():
            continue
        subprocess.run([sys.executable, str(ROOT / "render.py"), st.stem, "--thumb"], check=True)
        d["thumb_url"] = upload(ROOT / "out" / f"{st.stem}-thumb.jpg")
        st.write_text(json.dumps(d, ensure_ascii=False, indent=1))
        print(f"{st.stem} thumb: {d['thumb_url']}", flush=True)
    if not todo:
        print("nothing to build"); return
    # a lesson in parts (ep11a, ep11b, ep11c) is built in one run; otherwise one lesson per run
    base = todo[0].rstrip("abcdefgh")
    batch = [e for e in todo if e.rstrip("abcdefgh") == base] if todo[0] != base else [todo[0]]
    for ep in batch:
        subprocess.run([sys.executable, str(ROOT / "render.py"), ep], check=True)
        meta = json.loads((ROOT / "out" / f"{ep}-meta.json").read_text())
        meta["long_url"] = upload(ROOT / "out" / f"{ep}-long.mp4")
        meta["short_url"] = upload(ROOT / "out" / f"{ep}-short.mp4")
        meta["thumb_url"] = upload(ROOT / "out" / f"{ep}-thumb.jpg")
        meta["built_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        meta["published"] = False
        (ROOT / "status").mkdir(exist_ok=True)
        (ROOT / "status" / f"{ep}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))
        print(json.dumps(meta, ensure_ascii=False, indent=1), flush=True)


if __name__ == "__main__":
    main()
