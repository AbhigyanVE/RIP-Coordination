# The only file that talks to the CAM portal. Change the paths here once the juniors share their API.
import json, urllib.request
from config import CAM_PORTAL_URL

def _call(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(CAM_PORTAL_URL + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.load(r)

def get_requirements():
    return _call("GET", "/api/requirements")

def raise_hand(req_id, bdm_id):
    return _call("POST", f"/api/requirements/{req_id}/raise-hand", {"bdm_id": bdm_id})
