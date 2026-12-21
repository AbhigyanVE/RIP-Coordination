from fastapi import FastAPI, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
import config, store, cam_client

app = FastAPI()
app.add_middleware(SessionMiddleware, secret_key=config.SECRET_KEY)
tpl = Jinja2Templates(directory="templates")
go = lambda url: RedirectResponse(url, status_code=303)
addr = lambda name: f"{name.lower()}@rip.local"
CAM_ADDR = addr(config.CAM_USER)

def page(request, name, **ctx):
    return tpl.TemplateResponse(request, name, {"me": request.session.get("user"), **ctx})

# ---------- Login ----------
@app.get("/")
def home(request: Request):
    return go("/mail" if request.session.get("user") else "/login")

@app.get("/login")
def login_page(request: Request, error: int = 0):
    return page(request, "login.html", error=error)

@app.post("/login")
def login(request: Request, role: str = Form(), username: str = Form(), password: str = Form()):
    if role == "cam" and username == config.CAM_USER and password == config.CAM_PASSWORD:
        request.session["user"] = {"id": "CAM", "name": "CAM", "role": "CAM", "email": CAM_ADDR}
        return go("/mail")
    if role == "bdm" and password == config.BDM_PASSWORD:
        b = next((b for b in store.read("bdms.csv") if username.lower() in (b["name"].lower(), b["bdm_id"].lower())), None)
        if b:
            request.session["user"] = {"id": b["bdm_id"], "name": b["name"], "role": b["role"],
                                       "tech": b["technology"], "email": addr(b["name"])}
            return go("/mail")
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

# ---------- Requirements from the CAM portal (BDM/TL only) ----------
@app.get("/requirements")
def requirements(request: Request):
    me = request.session.get("user")
    if not me or me["id"] == "CAM":
        return go("/mail")
    try:
        reqs, error = cam_client.get_requirements(), ""
    except Exception:
        reqs, error = [], f"CAM portal not reachable at {config.CAM_PORTAL_URL}"
    return page(request, "requirements.html", reqs=reqs, error=error, cam=CAM_ADDR)

@app.post("/requirements/{req_id}/raise")
def raise_hand(request: Request, req_id: str):
    me = request.session.get("user")
    if me and me["id"] != "CAM":
        cam_client.raise_hand(req_id, me["id"])
    return go("/requirements")
