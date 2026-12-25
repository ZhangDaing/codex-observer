"""Zero-dependency GitHub upstream version checker and safe updater."""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile

REPO = "ZhangDaing/codex-observer"
BRANCH = "main"
VERSION = "1.0.1"
USER_AGENT = f"CodexObserver/{VERSION}"
CHECK_INTERVAL = 6 * 3600
APP_ROOT = Path(__file__).resolve().parent


@dataclass
class UpdateInfo:
    has_update: bool
    source: str  # "release" | "commit" | "none"
    current: str
    latest: str
    title: str = ""
    notes: str = ""
    url: str = ""
    download_url: str = ""
    asset_name: str = ""
    sha256: str = ""


def parse_version(text):
    """Parse a tag like 'v1.2.3' into a comparable integer tuple, or None."""
    if not text:
        return None
    m = re.match(r"^\s*v?(\d+)(?:\.(\d+))?(?:\.(\d+))?", str(text))
    if not m:
        return None
    return tuple(int(part or 0) for part in m.groups())


def is_newer_version(latest, current):
    a, b = parse_version(latest), parse_version(current)
    if a is None or b is None:
        return False
    return a > b


def _hidden_kwargs():
    """Suppress console windows when spawning helpers from a GUI / pythonw process."""
    if sys.platform != "win32":
        return {}
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 0
    return {
        "creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0),
        "startupinfo": si,
    }


def local_commit(repo_dir=APP_ROOT):
    if not (repo_dir / ".git").exists():
        return ""
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=str(repo_dir),
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            timeout=5,
            **_hidden_kwargs(),
        )
        return out.decode("utf8", "ignore").strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def _http_get_json(url, timeout=10):
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": USER_AGENT,
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf8"))


def _http_download(url, dest, timeout=60, progress=None):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp, dest.open("wb") as fp:
        total = int(resp.headers.get("Content-Length") or 0)
        done = 0
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
            fp.write(chunk)
            done += len(chunk)
            if progress:
                progress(done, total)


def _pick_exe_asset(release):
    for asset in release.get("assets") or []:
        name = str(asset.get("name") or "")
        if name.lower().endswith(".exe") and "codexobserver" in name.lower():
            digest = str(asset.get("digest") or "")
            sha256 = digest.split(":", 1)[1].lower() if digest.lower().startswith("sha256:") else ""
            return asset.get("browser_download_url") or "", name, sha256
    return "", "", ""


def check_update(
    repo=REPO,
    branch=BRANCH,
    current_version=VERSION,
    current_commit=None,
    frozen=None,
    timeout=10,
    fetcher=None,
):
    """Check GitHub Releases first, falling back to the upstream branch HEAD commit."""
    is_frozen = getattr(sys, "frozen", False) if frozen is None else frozen
    get_json = fetcher or (lambda url: _http_get_json(url, timeout=timeout))
    api_base = f"https://api.github.com/repos/{repo}"

    if current_commit is None:
        current_commit = "" if is_frozen else local_commit()

    # 1. Try latest GitHub Release
    try:
        release = get_json(f"{api_base}/releases/latest")
        if isinstance(release, dict) and release.get("tag_name"):
            tag = str(release["tag_name"]).strip()
            newer = is_newer_version(tag, current_version)
            exe_url, exe_name, sha256 = _pick_exe_asset(release)
            dl_url = exe_url if is_frozen else (release.get("zipball_url") or "")
            return UpdateInfo(
                has_update=newer,
                source="release",
                current=f"v{current_version.lstrip('v')}",
                latest=tag,
                title=str(release.get("name") or tag),
                notes=str(release.get("body") or "").strip()[:320],
                url=str(release.get("html_url") or f"https://github.com/{repo}/releases"),
                download_url=dl_url,
                asset_name=exe_name,
                sha256=sha256,
            )
    except urllib.error.HTTPError as exc:
        if exc.code != 404:
            raise
    except (ValueError, KeyError):
        pass

    # 2. Fallback to latest commit on branch (source installs only unless no release exists)
    commit = get_json(f"{api_base}/commits/{branch}")
    sha = str(commit.get("sha") or "").strip()
    if not sha:
        return UpdateInfo(False, "none", current_version, current_version)
    msg = str((commit.get("commit") or {}).get("message") or "").splitlines()[0].strip()
    short_cur = current_commit[:7] if current_commit else f"v{current_version.lstrip('v')}"
    short_new = sha[:7]
    newer = bool(current_commit) and not sha.startswith(current_commit[:7]) and sha != current_commit
    return UpdateInfo(
        has_update=newer,
        source="commit",
        current=short_cur,
        latest=short_new,
        title=msg,
        notes=msg,
        url=str(commit.get("html_url") or f"https://github.com/{repo}/commits/{branch}"),
        download_url="" if is_frozen else f"https://github.com/{repo}/archive/refs/heads/{branch}.zip",
        asset_name=f"{branch}.zip",
    )


def _safe_extract_zip(zip_path, dest_dir):
    dest_root = dest_dir.resolve()
    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.infolist():
            target = (dest_root / member.filename).resolve()
            if not str(target).startswith(str(dest_root) + os.sep) and target != dest_root:
                raise ValueError(f"Unsafe archive path: {member.filename}")
        zf.extractall(dest_root)


def _verify_sha256(path, expected):
    if not expected:
        return True
    h = hashlib.sha256()
    with path.open("rb") as fp:
        for chunk in iter(lambda: fp.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().lower() == expected.lower()


def _copy_source_tree(src_root, dst_root):
    """Copy updated source files while skipping local git/venv/cache directories."""
    skip_dirs = {".git", ".venv", "__pycache__", "build", "dist", "outputs"}
    for item in src_root.iterdir():
        if item.name in skip_dirs:
            continue
        target = dst_root / item.name
        if item.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            _copy_source_tree(item, target)
        elif item.is_file():
            if item.name.endswith((".exe", ".log", ".lock", ".request", ".sqlite")):
                continue
            shutil.copy2(item, target)


def _spawn_exe_swapper(old_exe, new_exe, pid):
    script_dir = Path(tempfile.gettempdir())
    script = script_dir / f"codex_observer_update_{pid}.cmd"
    backup = old_exe.with_suffix(".exe.bak")
    lines = [
        "@echo off",
        "setlocal",
        f'set "PID={pid}"',
        f'set "OLD={old_exe}"',
        f'set "NEW={new_exe}"',
        f'set "BAK={backup}"',
        ":wait",
        'tasklist /FI "PID eq %PID%" 2>NUL | find "%PID%" >NUL',
        "if not errorlevel 1 (",
        "  timeout /t 1 /nobreak >NUL",
        "  goto wait",
        ")",
        'copy /Y "%OLD%" "%BAK%" >NUL 2>&1',
        'move /Y "%NEW%" "%OLD%" >NUL 2>&1',
        'start "" "%OLD%"',
        'del "%~f0" >NUL 2>&1',
    ]
    script.write_text("\r\n".join(lines) + "\r\n", encoding="utf8")
    subprocess.Popen(
        ["cmd.exe", "/c", str(script)],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=True,
        **_hidden_kwargs(),
    )


def apply_update(info, app_root=APP_ROOT, frozen=None, progress=None):
    """Apply an available UpdateInfo. Returns (ok, message, should_restart)."""
    is_frozen = getattr(sys, "frozen", False) if frozen is None else frozen

    if not info or not info.has_update:
        return True, "当前已经是最新版本", False

    # Frozen .exe installation
    if is_frozen:
        if not info.download_url:
            return False, f"新版本 {info.latest} 未包含可执行文件，请前往发布页下载", False
        base = Path(os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()) / "CodexObserver" / "updates"
        base.mkdir(parents=True, exist_ok=True)
        dest = base / (info.asset_name or "CodexObserver.exe")
        try:
            _http_download(info.download_url, dest, progress=progress)
            if dest.stat().st_size < 1024 or not _verify_sha256(dest, info.sha256):
                dest.unlink(missing_ok=True)
                return False, "下载文件校验失败，已取消更新", False
            old_exe = Path(sys.executable).resolve()
            _spawn_exe_swapper(old_exe, dest, os.getpid())
            return True, f"已下载 {info.latest}，正在重启完成替换…", True
        except (OSError, urllib.error.URLError, ValueError) as exc:
            return False, f"下载更新失败：{exc}", False

    # Source checkout with .git
    if (app_root / ".git").exists():
        try:
            dirty = subprocess.check_output(
                ["git", "status", "--porcelain"],
                cwd=str(app_root),
                stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL,
                timeout=8,
                **_hidden_kwargs(),
            ).decode("utf8", "ignore").strip()
            if dirty:
                return False, "检测到本地有未提交修改，已跳过自动拉取以防覆盖", False
            res = subprocess.run(
                ["git", "pull", "--ff-only", "origin", BRANCH],
                cwd=str(app_root),
                capture_output=True,
                stdin=subprocess.DEVNULL,
                text=True,
                timeout=45,
                **_hidden_kwargs(),
            )
            if res.returncode != 0:
                detail = (res.stderr or res.stdout or "").strip().splitlines()
                return False, "git 拉取失败：" + (detail[-1] if detail else "未知错误"), False
            return True, f"已更新到 {info.latest}，正在重启挂件…", True
        except (OSError, subprocess.SubprocessError) as exc:
            return False, f"git 更新失败：{exc}", False

    # Plain ZIP source installation
    if not info.download_url:
        return False, "未找到可用的源码压缩包地址", False
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        archive = tmp_path / "update.zip"
        try:
            _http_download(info.download_url, archive, progress=progress)
            extract_dir = tmp_path / "extracted"
            extract_dir.mkdir()
            _safe_extract_zip(archive, extract_dir)
            roots = [p for p in extract_dir.iterdir() if p.is_dir()]
            src_root = roots[0] if len(roots) == 1 else extract_dir
            _copy_source_tree(src_root, app_root)
            return True, f"已更新到 {info.latest}，正在重启挂件…", True
        except (OSError, urllib.error.URLError, zipfile.BadZipFile, ValueError) as exc:
            return False, f"下载或解压更新失败：{exc}", False


def restart_self(delay=0.8):
    """Relaunch after a short delay so the single-instance lock is released cleanly."""
    if getattr(sys, "frozen", False):
        exe = str(Path(sys.executable).resolve())
        cwd = str(Path(sys.executable).parent)
        script = Path(tempfile.gettempdir()) / f"codex_observer_restart_{os.getpid()}.cmd"
        script.write_text(
            f'@echo off\r\ntimeout /t 1 /nobreak >NUL\r\nstart "" /D "{cwd}" "{exe}"\r\ndel "%~f0" >NUL 2>&1\r\n',
            encoding="utf8",
        )
        subprocess.Popen(
            ["cmd.exe", "/c", str(script)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            **_hidden_kwargs(),
        )
    else:
        script = str((APP_ROOT / "embedded.py").resolve())
        exe = sys.executable
        if exe.lower().endswith("python.exe"):
            pw = Path(exe).with_name("pythonw.exe")
            if pw.is_file():
                exe = str(pw)
        cmd = (
            f"import time, subprocess; time.sleep({float(delay)}); "
            f"subprocess.Popen({[exe, script]!r}, cwd={str(APP_ROOT)!r}, creationflags={getattr(subprocess, 'CREATE_NO_WINDOW', 0)})"
        )
        subprocess.Popen(
            [exe, "-c", cmd],
            cwd=str(APP_ROOT),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            **_hidden_kwargs(),
        )


def should_auto_check(cfg, now=None):
    if not cfg.get("auto_update", False):
        return False
    last = float(cfg.get("last_update_check") or 0)
    return (time.time() if now is None else now) - last >= CHECK_INTERVAL
