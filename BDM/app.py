import re
from urllib.parse import quote
from fastapi import FastAPI, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
import config, store, cam_client

app = FastAPI()
app.add_middleware(SessionMiddleware, secret_key=config.SECRET_KEY)
tpl = Jinja2Templates(directory="templates")
go = lambda url: RedirectResponse(url, status_code=303)
addr = lambda name: re.sub(r"[^a-z0-9]+", ".", name.lower()).strip(".") + "@rip.local"
CAM_ADDR = addr(config.CAM_USER)

def page(request, name, **ctx):
    return tpl.TemplateResponse(request, name, {"me": request.session.get("user"), **ctx})

# ---------- Login ----------
@app.get("/")
def home(request: Request):
    me = request.session.get("user")
    return go(landing(me) if me else "/login")

def landing(me):
    """BDM/TL starts on the leads list, the CAM on the mailbox."""
    return "/mail" if me["id"] == "CAM" else "/requirements"

@app.get("/login")
def login_page(request: Request, error: int = 0):
    return page(request, "login.html", error=error)

@app.post("/login")
def login(request: Request, role: str = Form(), username: str = Form(), password: str = Form()):
    if role == "cam" and username == config.CAM_USER and password == config.CAM_PASSWORD:
        request.session["user"] = {"id": "CAM", "name": "CAM", "role": "CAM", "email": CAM_ADDR}
        return go(landing(request.session["user"]))
    if role == "bdm" and password == config.BDM_PASSWORD:
        b = next((b for b in store.read("bdms.csv") if username.lower() in (b["name"].lower(), b["bdm_id"].lower())), None)
        if b:
            request.session["user"] = {"id": b["bdm_id"], "name": b["name"], "role": b["role"],
                                       "tech": b["technology"], "email": addr(b["name"])}
            return go(landing(request.session["user"]))
    return go("/login?error=1")

@app.get("/logout")
def logout(request: Request):
    request.session.clear()
    return go("/login")

# ---------- Mail ----------
@app.get("/mail")
def mailbox(request: Request, folder: str = "inbox"):
    me = request.session.get("user")
    if not me:
        return go("/login")
    key = "to" if folder == "inbox" else "from"
    mails = [m for m in store.read("emails.csv") if m[key] == me["email"]][::-1]
    return page(request, "mailbox.html", mails=mails, folder=folder)

@app.get("/mail/{email_id}")
def read_mail(request: Request, email_id: str):
    me = request.session.get("user")
    m = next((m for m in store.read("emails.csv") if m["email_id"] == email_id), None)
    if not me or not m or me["email"] not in (m["from"], m["to"]):
        return go("/mail")
    return page(request, "mail.html", m=m)

@app.get("/compose")
def compose_page(request: Request, to: str = "", subject: str = "", req_id: str = ""):
    me = request.session.get("user")
    if not me:
        return go("/login")
    contacts = [CAM_ADDR] if me["id"] != "CAM" else [addr(b["name"]) for b in store.read("bdms.csv")]
    return page(request, "compose.html", to=to, subject=subject, req_id=req_id,
                contacts=contacts, cc=config.COORD_EMAIL)

@app.post("/compose")
def send(request: Request, to: str = Form(), subject: str = Form(), body: str = Form(), req_id: str = Form("")):
    me = request.session.get("user")
    if not me:
        return go("/login")
    store.append("emails.csv", {"email_id": store.next_id("emails.csv", "M"), "from": me["email"], "to": to,
                                "cc": config.COORD_EMAIL, "subject": subject, "body": body,
                                "req_id": req_id, "sent_at": store.now()})
    return go("/mail?folder=sent")

# ---------- Leads from the CAM portal (BDM/TL only) ----------
@app.get("/requirements")
def requirements(request: Request, msg: str = ""):
    me = request.session.get("user")
    if not me or me["id"] == "CAM":
        return go("/mail")
    try:
        leads = cam_client.get_leads()
        mine = cam_client.my_hand_raises(me["id"])
        error = ""
    except cam_client.CamPortalError as e:
        leads, mine, error = [], {}, str(e)
    for lead in leads:
        lead["skill"] = cam_client.lead_skill(lead)
        lead["match"] = cam_client.matches_tech(me["tech"], lead)
        lead["my_status"] = mine.get(lead["lead_id"], "")
    # Every open lead, any skill. Your skill first (by requirement number),
    # then the rest by skill A-Z, then by requirement number.
    open_leads = sorted((l for l in leads if l["status"] == "open"),
                        key=lambda l: (not l["match"], "" if l["match"] else l["skill"].lower(), req_number(l)))
    # Leads you raised a hand on that are no longer open (assigned or paid), so you can see the outcome.
    past = sorted((l for l in leads if l["status"] != "open" and l["my_status"]), key=req_number)
    return page(request, "requirements.html", leads=open_leads, past=past, error=error, msg=msg, cam=CAM_ADDR, active="leads")

def req_number(lead):
    digits = "".join(c for c in lead["req_id"] if c.isdigit())
    return int(digits) if digits else 0

@app.post("/requirements/{lead_id}/raise")
def raise_hand(request: Request, lead_id: str):
    me = request.session.get("user")
    if not me or me["id"] == "CAM":
        return go("/mail")
    try:
        cam_client.raise_hand(lead_id, me["id"])
        msg = f"Hand raised on {lead_id}"
    except cam_client.CamPortalError as e:
        msg = str(e)
    return go(f"/requirements?msg={quote(msg)}")
