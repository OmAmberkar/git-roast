"""
Fetches a GitHub repo snapshot: metadata, full file tree, README and a few
text files. Uses the GitHub API for metadata and tree (2 calls) and
raw.githubusercontent.com for file contents, which keeps API quota use low.
"""
import os
import re
import logging
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed

log = logging.getLogger("git-roast.snapshot")

API = "https://api.github.com"
RAW = "https://raw.githubusercontent.com"
MAX_SAMPLE_FILES = 60  # text files scanned per roast (raw downloads, not API calls)
MAX_FILE_BYTES = 150_000

TEXT_EXTENSIONS = (
    ".py", ".js", ".ts", ".jsx", ".tsx", ".go", ".rs", ".java", ".cpp", ".c", ".h",
    ".cs", ".php", ".rb", ".sh", ".html", ".css", ".md", ".json", ".yml", ".yaml",
    ".toml", ".ini", ".cfg", ".txt", ".xml", ".env", ".dockerfile",
)
CODE_EXTENSIONS = TEXT_EXTENSIONS[:14]  # the languages we'd roast as code


class SnapshotError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


def _token() -> str:
    token = os.getenv("GITHUB_TOKEN", "").strip()
    return "" if token == "your_github_token_here" else token


def _get(url: str, accept: str = "application/vnd.github+json"):
    """GET with the optional token. Retries once without it if the token is rejected."""
    headers = {"User-Agent": "Git-Roast-App/1.0", "Accept": accept}
    token = _token()
    try:
        if token:
            res = requests.get(url, headers={**headers, "Authorization": f"Bearer {token}"}, timeout=10)
            if res.status_code == 401:
                log.warning("GITHUB_TOKEN rejected, retrying without it")
                res = requests.get(url, headers=headers, timeout=10)
        else:
            res = requests.get(url, headers=headers, timeout=10)
        return res
    except requests.RequestException as e:
        log.warning("GitHub request failed: %s", e)
        return None


def _shallow_depth(path: str) -> int:
    return path.count("/")


def _pick_sample_paths(blobs: list[dict], readme_path: str | None) -> tuple[list[str], int]:
    """Pick text files to scan: env and config first, then shallow code files.
    Returns (paths to scan, total candidate files before the cap)."""
    candidates = []
    for b in blobs:
        path = b["path"]
        name = path.lower()
        if b["size"] > MAX_FILE_BYTES or not name.endswith(TEXT_EXTENSIONS) and name.rsplit("/", 1)[-1] not in (
            "dockerfile", ".env", "requirements.txt", "package.json", "pyproject.toml",
        ):
            continue
        base = name.rsplit("/", 1)[-1]
        if base.startswith(".env") or base in ("package.json", "requirements.txt", "pyproject.toml", "dockerfile"):
            priority = 0          # secrets and manifests first
        elif name.endswith(CODE_EXTENSIONS):
            priority = 1          # then source code
        else:
            priority = 2          # docs, JSON, CSS and the rest only if there is room
        candidates.append((priority, _shallow_depth(path), path))
    candidates.sort()
    total = len(candidates)
    paths = [p for _, _, p in candidates][:MAX_SAMPLE_FILES]
    if readme_path and readme_path not in paths:
        paths.insert(0, readme_path)
    return paths, total


def fetch_snapshot(owner: str, repo: str, on_progress=None) -> dict:
    """Fetch the repo snapshot. on_progress(percent_0_to_100, stage_label) is optional."""
    def report(pct: int, stage: str):
        if on_progress:
            on_progress(pct, stage)

    report(5, "Reading repo metadata")
    meta_res = _get(f"{API}/repos/{owner}/{repo}")
    if meta_res is None:
        raise SnapshotError(502, "GITHUB_UNREACHABLE")
    if meta_res.status_code == 404:
        raise SnapshotError(404, "REPO_NOT_FOUND_OR_PRIVATE")
    if meta_res.status_code == 403:
        raise SnapshotError(403, "GITHUB_RATE_LIMIT_EXCEEDED")
    if meta_res.status_code != 200:
        raise SnapshotError(502, "COULD_NOT_FETCH_GITHUB_CONTENT")

    meta = meta_res.json()
    branch = meta.get("default_branch") or "main"

    report(15, "Mapping the file tree")
    tree_res = _get(f"{API}/repos/{owner}/{repo}/git/trees/{branch}?recursive=1")
    if tree_res is None or tree_res.status_code != 200:
        raise SnapshotError(502, "COULD_NOT_READ_REPO_TREE")
    tree_json = tree_res.json()
    entries = tree_json.get("tree", [])
    blobs = [
        {"path": e["path"], "size": e.get("size", 0)}
        for e in entries
        if e.get("type") == "blob"
    ]
    tree = [{"path": e["path"], "type": e.get("type"), "size": e.get("size", 0)} for e in entries]

    readme_path = next(
        (b["path"] for b in blobs if "/" not in b["path"] and re.match(r"(?i)^readme(\.\w+)?$", b["path"])),
        None,
    )

    sample, candidate_total = _pick_sample_paths(blobs, readme_path)

    def download(path: str):
        # One failed or slow file is skipped, it does not fail the whole roast.
        try:
            raw = requests.get(f"{RAW}/{owner}/{repo}/{branch}/{path}", timeout=10,
                               headers={"User-Agent": "Git-Roast-App/1.0"})
        except requests.RequestException:
            return path, None
        return path, (raw.text[:MAX_FILE_BYTES] if raw.status_code == 200 else None)

    # Sample files take the band from 25% to 55%. Downloads run 8 at a time.
    fetched: dict[str, str] = {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(download, p) for p in sample]
        for done, future in enumerate(as_completed(futures), start=1):
            path, text = future.result()
            report(25 + round(30 * done / max(len(sample), 1)), f"Reading {path.split('/')[-1]}")
            if text is not None:
                fetched[path] = text
    # Keep the original priority order so findings stay deterministic.
    files: dict[str, str] = {p: fetched[p] for p in sample if p in fetched}
    report(55, "Snapshot ready")

    return {
        "meta": {
            "default_branch": branch,
            "archived": bool(meta.get("archived")),
            "description": meta.get("description") or "",
            "license": (meta.get("license") or {}).get("spdx_id"),
        },
        "tree": tree,
        "truncated": bool(tree_json.get("truncated")),
        "readme_path": readme_path,
        "files": files,
        "files_candidates": candidate_total,
    }
