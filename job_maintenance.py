"""Small maintenance helpers for the single-owner persistent job queue."""
import asyncio
import re
import shutil
import time
from pathlib import Path


def _consume_task_result(task):
    try:
        task.exception()
    except (asyncio.CancelledError, Exception):
        pass


async def await_with_heartbeat(awaitable, touch, interval_seconds=5):
    """Keep a persistent job lease fresh while a blocking worker runs in a thread."""
    task = asyncio.ensure_future(awaitable)
    try:
        while True:
            done, _ = await asyncio.wait({task}, timeout=max(0.01, interval_seconds))
            if done:
                return task.result()
            touch()
    except asyncio.CancelledError:
        # asyncio cannot stop a native inference thread; leave it detached while
        # shutdown requeues the durable job and consume any eventual exception.
        task.add_done_callback(_consume_task_result)
        raise


def cleanup_orphan_workdirs(job_root, referenced_paths, min_age_seconds=3600, now=None):
    """Remove only old, unreferenced NED job directories after interrupted uploads."""
    root = Path(job_root).resolve()
    if not root.is_dir():
        return []
    referenced_dirs = set()
    for value in referenced_paths:
        try:
            candidate = Path(value).resolve()
            candidate.relative_to(root)
            referenced_dirs.add(candidate.parent)
        except (OSError, ValueError):
            continue

    current_time = time.time() if now is None else float(now)
    removed = []
    safe_names = re.compile(r"(?:analysis-[0-9a-f]{32}|[0-9a-f]{32})$")
    for child in root.iterdir():
        if child.is_symlink() or not child.is_dir() or not safe_names.fullmatch(child.name):
            continue
        resolved = child.resolve()
        if resolved in referenced_dirs:
            continue
        try:
            latest_activity = child.stat().st_mtime
            for entry in child.rglob("*"):
                if entry.is_symlink():
                    continue
                try:
                    latest_activity = max(latest_activity, entry.stat().st_mtime)
                except OSError:
                    continue
            age = current_time - latest_activity
        except OSError:
            continue
        if age < max(0, min_age_seconds):
            continue
        shutil.rmtree(child, ignore_errors=True)
        if not child.exists():
            removed.append(child)
    return removed
