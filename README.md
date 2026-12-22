# RIP-Coordination 🪦

> Because "just following up on my last email" deserved to be automated.

**Status:** scrapped. We set out to bury manual coordination. Manual coordination attended our funeral instead.

## What it was meant to do

A client needs something. A CAM writes it down. A hundred BDMs and TLs raise their hands. Then everyone emails everyone, with Coordination in CC, quietly losing the will to live.

We put all of that in Python.

## The cast

| Folder | Who | What they do |
|---|---|---|
| `client/` | Client | Wants an app. Will explain which one later. |
| `CAM/` | CAM | Stands between two people who could have just talked. |
| `BDM/` | BDM / TL | Raises a hand first, reads the requirement second. |
| `hub/` | You | Becomes any of the above without a password. Very secure. |

## How to run it, if you must

1. Copy `.env.example` to `.env` and replace the dummy values. Yes, all of them.
2. Run:

```
pip install -r requirements.txt
python main.py
```

3. The hub opens at http://localhost:8003. Click things and feel productive.

| Portal | URL |
|---|---|
| Hub | http://localhost:8003 |
| Client | http://localhost:8000/portal/ |
| CAM | http://localhost:8001/portal/ |
| BDM / TL | http://localhost:8002 |

## The flow

1. The client submits a requirement.
2. The CAM publishes it as a lead.
3. BDMs and TLs raise their hands. First come, first served, like a buffet.
4. The winner emails the CAM. Coordination is in CC, as tradition demands.
5. The client pays, and everyone acts surprised.

## Architecture

- **Database:** CSV files. We said what we said.
- **Backend:** FastAPI, four times, because one felt lonely.
- **Security:** the hub signs you in as anyone. Keep it on localhost, and keep real client data out.

## What never got built

The 6-hour reminder for unanswered emails, also known as the entire point.

## Credits

Built by three people, merged into one repo, and survived by its commit history.