# Settings come from the .env in the main RIP-Coordination folder.
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")  # does nothing if main.py already set them

CAM_PORTAL_URL = os.getenv("CAM_PORTAL_URL", "http://localhost:8001")
COORD_EMAIL = os.getenv("COORD_EMAIL", "coordination@rip.local")  # CC'd on every mail
CAM_USER = os.getenv("CAM_USER", "cam")
CAM_PASSWORD = os.environ["CAM_PASSWORD"]
BDM_PASSWORD = os.environ["BDM_PASSWORD"]  # same password for every BDM/TL
SECRET_KEY = os.environ["BDM_SECRET_KEY"]
