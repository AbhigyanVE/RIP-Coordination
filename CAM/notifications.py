"""Mock email sender.

Isolated on purpose: to switch to real email (e.g. Microsoft Graph API), replace the body of
``send_assignment_email`` only. Callers rely on: returns True on success, may raise on failure.
"""

from __future__ import annotations

import sys

import storage


def bdm_address(bdm_id: str) -> str:
    # Demo placeholder: there is no BDM directory yet, so derive a fake address.
    return f"{bdm_id.lower()}@example.com"


def _console(text: str) -> None:
    # Never let a console encoding problem (e.g. Windows cp1252 + en dash) fail the "send".
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    print(text.encode(encoding, errors="replace").decode(encoding, errors="replace"), flush=True)


def send_assignment_email(lead: dict, requirement: dict, bdm_id: str) -> bool:
    """Mock-send the 'lead assigned' email: log it to data/outbox.csv and print it."""
    subject = f"New lead assigned: {lead['lead_id']} – {requirement.get('title', '')}"
    body = (
        f"Hello {bdm_id},\n\n"
        f"You have been assigned lead {lead['lead_id']}.\n\n"
        f"Client: {requirement.get('client_name', '')}\n"
        f"Title: {requirement.get('title', '')}\n"
        f"Technology: {requirement.get('technology', '')}\n"
        f"CAM: {lead.get('cam_name', '')}\n\n"
        f"Please contact the CAM to coordinate next steps."
    )
    to = bdm_address(bdm_id)
    sent_at = storage.now_second()

    with storage.locked(storage.OUTBOX):
        email_id = storage.next_id(storage.read_rows(storage.OUTBOX), "email_id", "E")
        storage.append_row(storage.OUTBOX, {
            "email_id": email_id, "lead_id": lead["lead_id"], "to": to,
            "subject": subject, "body": body, "sent_at": sent_at,
        })

    _console(f"[MOCK EMAIL {email_id}] to={to} | {subject}\n{body}\n")
    return True
