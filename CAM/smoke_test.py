"""Acceptance checks (spec section 11).

Runs against a temporary data folder seeded with the section 9 seed data (the test writes
requirements.csv itself, standing in for the Client portal), so the real data/ folder is
never touched. Usage:  python smoke_test.py
"""

from __future__ import annotations

import csv
import shutil
import tempfile
import threading
from pathlib import Path

from fastapi.testclient import TestClient

import storage

TMP = Path(tempfile.mkdtemp(prefix="cam_smoke_"))
storage.DATA_DIR = TMP
storage.REQUIREMENTS_PATH = None  # use TMP/requirements.csv, ignore CAM_REQUIREMENTS_CSV

# Stand-in for the Client portal: it owns requirements.csv (the CAM portal only reads it).
REQUIREMENTS_CSV = """req_id,client_name,title,description,technology,created_at
R001,Acme Corp,Chatbot for support,Need an AI chatbot for customer queries,AI,2026-12-21 10:00
R002,Blue Retail,E-commerce site,Online store with payments,PHP,2026-12-21 10:05
R003,Green Foods,Mobile ordering app,Grocery ordering app,Flutter,2026-12-21 10:10
"""
(TMP / "requirements.csv").write_text(REQUIREMENTS_CSV, encoding="utf-8")

from main import app  # noqa: E402  (import after DATA_DIR is redirected)

CAM = {"cam_name": "CAM_Rahul"}


def raises_by_bdm(client: TestClient, lead_id: str) -> dict[str, str]:
    r = client.get(f"/api/leads/{lead_id}/hand-raises")
    assert r.status_code == 200, r.text
    return {h["bdm_id"]: h["status"] for h in r.json()}


def csv_rows(name: str) -> list[dict]:
    with open(TMP / f"{name}.csv", newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def check(n: int, label: str) -> None:
    print(f"  [PASS] {n}. {label}")


def run() -> None:
    with TestClient(app) as client:
        # 1
        leads = {lead["lead_id"]: lead for lead in client.get("/api/leads").json()}
        l1 = leads["L001"]
        assert l1["status"] == "open"
        assert l1["hand_raise_count"] == 2
        assert l1["communication_status"] == "Hand raises received – awaiting CAM decision"
        check(1, "L001 open, 2 hand raises, awaiting CAM decision")

        # 2
        r = client.post("/api/requirements/R002/publish", json=CAM)
        assert r.status_code == 200, r.text
        assert r.json()["lead"]["lead_id"] == "L002" and r.json()["lead"]["status"] == "open"
        assert client.get("/api/requirements/R002").json()["requirement"]["review_status"] == "published"
        r = client.post("/api/requirements/R002/publish", json=CAM)
        assert r.status_code == 409, r.text
        check(2, "publish R002 -> L002 open; publish again -> 409")

        # 3
        r = client.post("/api/leads/L002/hand-raise", json={"bdm_id": "B017"})
        assert r.status_code == 201 and r.json()["status"] == "pending", r.text
        r = client.post("/api/leads/L002/hand-raise", json={"bdm_id": "B017"})
        assert r.status_code == 409, r.text
        check(3, "hand raise on L002 by B017 OK; duplicate -> 409")

        # 4
        r = client.post("/api/leads/L001/assign", json={"bdm_id": "B099", **CAM})
        assert r.status_code == 400, r.text
        check(4, "assign L001 to B099 (no hand raise) -> 400")

        # 5
        r = client.post("/api/leads/L001/assign", json={"bdm_id": "B042", **CAM})
        assert r.status_code == 200, r.text
        lead = r.json()["lead"]
        assert lead["status"] == "assigned" and lead["assigned_to"] == "B042"
        assert lead["email_status"] == "sent" and lead["email_sent_at"]
        assert lead["communication_status"] == "Assigned – email sent"
        assert raises_by_bdm(client, "L001") == {"B017": "not_selected", "B042": "selected"}
        outbox = csv_rows("outbox")
        assert len(outbox) == 1 and outbox[0]["lead_id"] == "L001"
        assert outbox[0]["subject"] == "New lead assigned: L001 – Chatbot for support"
        assert len(client.get("/api/emails").json()) == 1
        check(5, "assign L001 to B042; B042 selected, B017 not_selected; email logged, sent")

        # 6
        r = client.post("/api/leads/L001/assign", json={"bdm_id": "B017", **CAM})
        assert r.status_code == 409 and "already assigned to B042" in r.json()["detail"], r.text
        r = client.post("/api/leads/L001/hand-raise", json={"bdm_id": "B123"})
        assert r.status_code == 409, r.text
        check(6, "assign L001 again -> 409; hand raise on L001 -> 409")

        # 7
        r = client.post("/api/leads/L001/release", json=CAM)
        assert r.status_code == 200, r.text
        lead = r.json()["lead"]
        assert lead["status"] == "open" and lead["assigned_to"] == "" and lead["assigned_at"] == ""
        assert lead["email_status"] == "not_sent"
        assert raises_by_bdm(client, "L001") == {"B017": "pending", "B042": "pending"}
        check(7, "release L001 -> open, hand raises back to pending")

        # 8
        r = client.post("/api/leads/L001/assign", json={"bdm_id": "B017", **CAM})
        assert r.status_code == 200, r.text
        r = client.post("/api/leads/L001/mark-paid", json=CAM)
        assert r.status_code == 200 and r.json()["lead"]["status"] == "paid", r.text
        assert r.json()["lead"]["communication_status"] == "Closed – paid"
        for path, body in [("assign", {"bdm_id": "B017", **CAM}), ("release", CAM),
                           ("mark-paid", CAM)]:
            r = client.post(f"/api/leads/L001/{path}", json=body)
            assert r.status_code == 409, (path, r.text)
        check(8, "assign L001 to B017, mark paid; further assign/release -> 409")

        # 9
        n = 20
        before = len(csv_rows("hand_raises"))
        barrier = threading.Barrier(n)
        statuses: list[int] = []
        lock = threading.Lock()

        def worker(i: int) -> None:
            barrier.wait()
            resp = client.post("/api/leads/L002/hand-raise", json={"bdm_id": f"B{200 + i}"})
            with lock:
                statuses.append(resp.status_code)

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(n)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        assert statuses == [201] * n, statuses
        rows = csv_rows("hand_raises")  # parses -> file not corrupted
        assert len(rows) == before + n, (before, len(rows))
        new = [r for r in rows if r["lead_id"] == "L002" and r["bdm_id"].startswith("B2")]
        assert sorted(r["bdm_id"] for r in new) == [f"B{200 + i}" for i in range(n)]
        assert all(set(r) == set(storage.COLUMNS["hand_raises"]) and all(r.values()) for r in rows)
        assert client.get("/api/leads/L002").json()["lead"]["hand_raise_count"] == n + 1
        check(9, "20 concurrent hand raises -> exactly 20 rows, file intact")

        # extras: 404s and dashboard
        assert client.get("/api/leads/L999").status_code == 404
        assert client.post("/api/requirements/R999/reject", json=CAM).status_code == 404
        d = client.get("/api/dashboard").json()
        assert d["leads_by_status"] == {"open": 1, "assigned": 0, "paid": 1}
        assert d["leads_awaiting_cam_decision"] == 1 and d["pending_hand_raises"] == 21
        assert client.get("/", follow_redirects=False).headers["location"] == "/docs"

        # extras: reject flow (stored in CAM-only rejections.csv)
        r = client.post("/api/requirements/R003/reject", json={**CAM, "review_note": "unclear"})
        assert r.status_code == 200 and r.json()["requirement"]["review_status"] == "rejected"
        assert r.json()["requirement"]["review_note"] == "unclear"
        assert client.post("/api/requirements/R003/publish", json=CAM).status_code == 409

        # extras: requirements.csv is read-only for the CAM portal (byte-for-byte unchanged)
        assert (TMP / "requirements.csv").read_text(encoding="utf-8") == REQUIREMENTS_CSV
        assert client.post("/api/requirements", json={"title": "x"}).status_code == 405

        # extras: a requirement the Client portal adds later shows up as pending
        with open(TMP / "requirements.csv", "a", encoding="utf-8") as fh:
            fh.write("R004,Late Co,New site,Added by client portal,React,2026-12-21 11:00\n")
        r4 = client.get("/api/requirements/R004").json()["requirement"]
        assert r4["review_status"] == "pending" and r4["client_name"] == "Late Co"

        # extras: shared CSVs keep exactly the agreed structure
        expected = {
            "leads": "lead_id,req_id,cam_name,status,assigned_to,posted_at,assigned_at",
            "hand_raises": "lead_id,bdm_id,raised_at",
        }
        for name, header in expected.items():
            first = (TMP / f"{name}.csv").read_text(encoding="utf-8").splitlines()[0]
            assert first == header, (name, first)
        print("  [PASS] extras: 404s, dashboard, reject, requirements.csv read-only, exact headers")


if __name__ == "__main__":
    try:
        print(f"Smoke test (temp data folder: {TMP})")
        run()
        print("ALL CHECKS PASSED")
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
