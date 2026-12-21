"""CSV storage layer. ALL file access goes through this module.

Requirements are NOT stored here: they are fetched live from the Client portal's
GET /api/integration/requirements (see client_portal.py). read_rows(REQUIREMENTS) returns them.

Shared CSVs use exactly the agreed structure (no extra columns):
    leads.csv         lead_id,req_id,cam_name,status,assigned_to,posted_at,assigned_at (CAM)
    hand_raises.csv   lead_id,bdm_id,raised_at                                      (BDM/TL)
CAM-only files:
    rejections.csv    req_id,cam_name,review_note,rejected_at
    outbox.csv        email_id,lead_id,to,subject,body,sent_at   (mock email log)

Concurrency model (demo):
- One re-entrant lock per CSV file, held for the whole read -> modify -> write cycle
  (use ``with locked(LEADS, HAND_RAISES): ...`` in the service layer).
- Locks are always acquired in a fixed order (LOCK_ORDER) to avoid deadlocks.
- Full rewrites are atomic: write a temp file in the same folder, then os.replace().
- Locks are in-process only, so Uvicorn must run with a SINGLE worker.
"""

from __future__ import annotations

import csv
import os
import tempfile
import threading
import time
from contextlib import ExitStack, contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator

import client_portal

# India has no DST, so a fixed offset is exact and avoids needing tzdata on Windows.
IST = timezone(timedelta(hours=5, minutes=30), "Asia/Kolkata")

# Can be overridden with the CAM_DATA_DIR env var, or by setting storage.DATA_DIR (tests).
DATA_DIR = Path(os.environ.get("CAM_DATA_DIR", Path(__file__).resolve().parent / "data"))

REQUIREMENTS = "requirements"
REJECTIONS = "rejections"

# Requirements are owned by the Client portal and read through its integration API only.
READ_ONLY = {REQUIREMENTS}
LEADS = "leads"
HAND_RAISES = "hand_raises"
OUTBOX = "outbox"

COLUMNS: dict[str, list[str]] = {
    REQUIREMENTS: ["req_id", "client_name", "title", "description", "technology", "created_at"],
    REJECTIONS: ["req_id", "cam_name", "review_note", "rejected_at"],
    LEADS: ["lead_id", "req_id", "cam_name", "status", "assigned_to", "posted_at", "assigned_at"],
    HAND_RAISES: ["lead_id", "bdm_id", "raised_at"],
    OUTBOX: ["email_id", "lead_id", "to", "subject", "body", "sent_at"],
}

# CAM-owned files start empty (header only): every lead must come from a real Client portal
# requirement that a CAM published, so no demo rows are seeded.
SEED: dict[str, list[dict[str, str]]] = {REJECTIONS: [], LEADS: [], HAND_RAISES: [], OUTBOX: []}

LOCK_ORDER = [REQUIREMENTS, REJECTIONS, LEADS, HAND_RAISES, OUTBOX]
_locks: dict[str, threading.RLock] = {name: threading.RLock() for name in LOCK_ORDER}

_LINE_END = "\n"


# --------------------------------------------------------------------------- time / ids

def now_minute() -> str:
    """Local time as YYYY-MM-DD HH:MM."""
    return datetime.now(IST).strftime("%Y-%m-%d %H:%M")


def now_second() -> str:
    """Local time as YYYY-MM-DD HH:MM:SS."""
    return datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S")


def next_id(rows: list[dict[str, str]], key: str, prefix: str, width: int = 3) -> str:
    """Next sequential id, e.g. L001 -> L002. Ignores ids that don't match the prefix."""
    highest = 0
    for row in rows:
        value = row.get(key, "")
        if value.startswith(prefix) and value[len(prefix):].isdigit():
            highest = max(highest, int(value[len(prefix):]))
    return f"{prefix}{highest + 1:0{width}d}"


# --------------------------------------------------------------------------- locking

@contextmanager
def locked(*names: str) -> Iterator[None]:
    """Hold the locks for the given files (in a fixed global order) for a whole cycle."""
    with ExitStack() as stack:
        for name in sorted(set(names), key=LOCK_ORDER.index):
            stack.enter_context(_locks[name])
        yield


# --------------------------------------------------------------------------- file I/O

def _path(name: str) -> Path:
    return Path(DATA_DIR) / f"{name}.csv"


def _check_writable(name: str) -> None:
    if name in READ_ONLY:
        raise PermissionError(f"{name} are owned by the Client portal; the CAM portal only reads them")


def _read_header(name: str) -> list[str] | None:
    path = _path(name)
    if not path.exists():
        return None
    with open(path, "r", newline="", encoding="utf-8-sig") as fh:
        return next(csv.reader(fh), None)


def read_rows(name: str) -> list[dict[str, str]]:
    """Read all rows of a CSV file (only the agreed columns; missing values become '').

    REQUIREMENTS is special: it is fetched live from the Client portal API, not from a file.
    Rows without the first (id) column are skipped, e.g. blank lines in a teammate's file.
    Retries briefly if another program (the Client portal, Excel, OneDrive) holds the file.
    """
    with _locks[name]:
        if name == REQUIREMENTS:
            return client_portal.fetch_requirements()
        path = _path(name)
        key = COLUMNS[name][0]
        for attempt in range(20):
            if not path.exists():
                return []
            try:
                with open(path, "r", newline="", encoding="utf-8-sig") as fh:
                    rows = [
                        {col: (raw.get(col) or "").strip() for col in COLUMNS[name]}
                        for raw in csv.DictReader(fh)
                    ]
                return [r for r in rows if r[key]]
            except PermissionError:
                if attempt == 19:
                    raise
                time.sleep(0.05)
        return []


def _replace_with_retry(src: str, dst: Path) -> None:
    # On Windows the target can be briefly held open (e.g. OneDrive sync, antivirus).
    for attempt in range(20):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if attempt == 19:
                raise
            time.sleep(0.05)


def write_rows(name: str, rows: list[dict[str, str]]) -> None:
    """Atomically rewrite a whole CSV file with exactly the agreed header."""
    _check_writable(name)
    with _locks[name]:
        path = _path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        header = COLUMNS[name]
        fd, tmp = tempfile.mkstemp(prefix=f".{name}.", suffix=".tmp", dir=path.parent)
        try:
            with os.fdopen(fd, "w", newline="", encoding="utf-8") as fh:
                writer = csv.DictWriter(fh, fieldnames=header, lineterminator=_LINE_END)
                writer.writeheader()
                for row in rows:
                    writer.writerow({col: row.get(col, "") for col in header})
                fh.flush()
                os.fsync(fh.fileno())
            _replace_with_retry(tmp, path)
        except BaseException:
            if os.path.exists(tmp):
                os.remove(tmp)
            raise


def append_row(name: str, row: dict[str, str]) -> None:
    """Append one row under the file's lock.

    If the file is missing or its header differs from the agreed one, fall back to an
    atomic full rewrite so columns stay aligned.
    """
    _check_writable(name)
    with _locks[name]:
        path = _path(name)
        header = COLUMNS[name]
        if _read_header(name) != header:
            write_rows(name, read_rows(name) + [row])
            return
        with open(path, "rb") as fh:
            fh.seek(0, os.SEEK_END)
            needs_newline = False
            if fh.tell() > 0:
                fh.seek(-1, os.SEEK_END)
                needs_newline = fh.read(1) not in (b"\n", b"\r")
        with open(path, "a", newline="", encoding="utf-8") as fh:
            if needs_newline:
                fh.write(_LINE_END)
            writer = csv.DictWriter(fh, fieldnames=header, lineterminator=_LINE_END)
            writer.writerow({col: row.get(col, "") for col in header})
            fh.flush()
            os.fsync(fh.fileno())


def init_storage() -> None:
    """Create missing CAM-owned CSV files (header only) and normalise any whose header
    differs from the agreed structure. Requirements live in the Client portal: only a
    connection check is made (a failure is a warning, the CAM portal still starts)."""
    Path(DATA_DIR).mkdir(parents=True, exist_ok=True)
    try:
        count = len(client_portal.fetch_requirements())
        print(f"[INFO] Client portal OK at {client_portal.BASE_URL}: {count} requirement(s)",
              flush=True)
    except client_portal.ClientPortalError as exc:
        print(f"[WARN] {exc} - requirements will load once the Client portal is reachable.",
              flush=True)
    for name in LOCK_ORDER:
        if name in READ_ONLY:
            continue
        with _locks[name]:
            if not _path(name).exists():
                write_rows(name, [dict(r) for r in SEED[name]])
            elif _read_header(name) != COLUMNS[name]:
                write_rows(name, read_rows(name))
