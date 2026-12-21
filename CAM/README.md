# CAM Portal API (demo)

The backend for the **Client Account Manager (CAM) portal**. It has no frontend: you work with it through Swagger UI at `/docs`.
Data is stored in CSV files in `data/`. This is a temporary demo store, and PostgreSQL will replace it later.
Requirements are read from the Client portal's `requirements.csv`. The BDM/SDM portal calls this API, so endpoint paths, field names and status values are a shared contract.

## 1. Install

```bash
pip install -r requirements.txt
```

Python 3.10 or newer is required.

## 2. Run (single worker only)

```bash
uvicorn main:app --host 0.0.0.0 --port 8000
```

> **Run only one worker.** File locking happens inside the process. With `--workers N` (N > 1), or with several Uvicorn processes, the CSV files can be corrupted.

On startup, any missing CAM-owned CSV file in `data/` is created with its header and seed data. To reset the demo, delete everything in `data/` except `requirements.csv`, then start the server again.

### Where requirements come from

The **Client portal** creates requirements and writes `requirements.csv`. The CAM portal only **reads** that file. It never creates, edits or rewrites it, and there is no create-requirement endpoint. New rows show up as `pending` on the next request, with no restart needed.

The CAM portal reads `data/requirements.csv` by default. To read your teammate's file directly, set its path before you start the server:

```powershell
$env:CAM_REQUIREMENTS_CSV = "C:\path\to\client-portal\data\requirements.csv"
uvicorn main:app --host 0.0.0.0 --port 8000
```

If the file doesn't exist yet, a warning is printed and the requirement list is empty until it appears.

## 3. Open Swagger

Open <http://localhost:8000/docs>. Uvicorn's log says `http://0.0.0.0:8000`, but `0.0.0.0` only means "listen on every network interface". A browser can't open that address, so use `localhost` or `127.0.0.1`. ReDoc is at `/redoc`, and `/` redirects to `/docs`.
Every request form is pre-filled with an example. Click **Try it out**, then **Execute**.

## 4. Share with teammates (Cloudflare Tunnel, no account needed)

```bash
cloudflared tunnel --url http://localhost:8000
```

Send teammates the printed `https://….trycloudflare.com` link with `/docs` added to the end.
Keep the laptop, the server and the tunnel running. The link changes every time the tunnel restarts.

## 5. Demo walkthrough

1. **GET `/api/dashboard`**: overall counts. Requirement R002 is `pending`. Lead L001 is `open` with 2 hand raises.
2. **GET `/api/requirements?review_status=pending`**: requirements waiting for review.
3. **POST `/api/requirements/R002/publish`** with `{"cam_name": "CAM_Rahul"}` creates lead **L002** with status `open`.
   You can also use **POST `/api/requirements/{id}/reject`** with a `review_note`.
4. **POST `/api/leads/L002/hand-raise`** with `{"bdm_id": "B017"}`. This is what the BDM/SDM portal sends.
5. **GET `/api/leads/L001`**: the lead, its requirement, and its hand raises, oldest first.
6. **POST `/api/leads/L001/assign`** with `{"bdm_id": "B042", "cam_name": "CAM_Rahul"}`. B042 becomes `selected`, B017 becomes `not_selected`, and a mock email is logged.
7. **GET `/api/emails`**: the mock outbox. Each email is also printed in the server console.
8. **POST `/api/leads/L001/release`** puts the lead back to `open`. **POST `/api/leads/L001/mark-paid`** closes it.
9. **GET `/api/bdm/B017/hand-raises`**: one BDM's hand raises and their outcomes.

Lifecycle rules:

- Requirement: `pending → published | rejected`.
- Lead: `open → assigned → paid`. Release moves `assigned` back to `open`.
- The lead must be `open` to accept a hand raise or an assignment.
- A BDM can only be assigned a lead if they raised a hand on it. Otherwise the API returns 400.
- Errors: unknown id returns 404. An invalid state change returns 409 with a message such as `Lead L001 is already assigned to B017`.

## 6. Tests

```bash
python smoke_test.py
```

The smoke test runs the spec's acceptance checks against a temporary data folder seeded with the demo data. Your real `data/` is never touched. One check sends 20 hand raises at the same time.

## Files

| File | Purpose |
|---|---|
| `main.py` | FastAPI app, CORS, routes, Swagger metadata |
| `models.py` | Pydantic request/response models |
| `services.py` | Business rules: publish, reject, hand raise, assign, release, mark paid |
| `storage.py` | All CSV access: one lock per file, atomic rewrites, seed data |
| `notifications.py` | Mock email sender. Replace only this to switch to Microsoft Graph |
| `data/*.csv` | See the CSV structure below |

## CSV structure

The shared files contain exactly these columns, and nothing else is added to them:

| File | Owner | Columns |
|---|---|---|
| `requirements.csv` | Client | `req_id,client_name,title,description,technology,created_at` |
| `leads.csv` | CAM | `lead_id,req_id,cam_name,status,assigned_to,posted_at,assigned_at` (status: `open → assigned → paid`) |
| `hand_raises.csv` | BDM/TL | `lead_id,bdm_id,raised_at` |
| `rejections.csv` | CAM only | `req_id,cam_name,review_note,rejected_at` |
| `outbox.csv` | CAM only | `email_id,lead_id,to,subject,body,sent_at` (mock email log) |

The API works out these values when it responds. They are never stored:

- **Requirement `review_status`:** `published` if the requirement has a lead, `rejected` if it is listed in `rejections.csv`, and `pending` otherwise.
- **Hand raise `status`:** `pending` while the lead is open. Once the lead is assigned or paid, the assignee is `selected` and everyone else is `not_selected`.
- **Lead `email_status`:** `not_sent` while the lead is open. After assignment, it is `sent` if `outbox.csv` has the assignment email, and `failed` otherwise.

On startup, any CAM-owned CSV whose header differs from this structure is rewritten to match it. `requirements.csv` is never touched.

## ⚠️ Demo only

- There is no login or authentication, and CORS accepts every origin. Anyone with the link can change data.
- **Do not put real client data in it.**
- Email addresses are placeholders (`<bdm_id>@example.com`), and no real email is sent.
