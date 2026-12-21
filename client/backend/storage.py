import csv
import os

from pathlib import Path
from threading import RLock
from tempfile import NamedTemporaryFile
from datetime import datetime, timezone, timedelta


# ==============================
# FILE CONFIGURATION
# ==============================

BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data"

USERS_FILE = DATA_DIR / "users.csv"

REQUIREMENTS_FILE = DATA_DIR / "requirements.csv"

SEQUENCE_FILE = DATA_DIR / "requirement_sequence.txt"

LOCK = RLock()

IST = timezone(timedelta(hours=5, minutes=30))


USER_FIELDS = [
    "id",
    "name",
    "email",
    "password_hash",
    "is_active",
    "created_at"
]


REQUIREMENT_FIELDS = [
    "req_id",
    "client_name",
    "title",
    "description",
    "technology",
    "created_at"
]


# ==============================
# CURRENT TIMESTAMP
# ==============================

def current_time():

    return datetime.now(IST).strftime(
        "%Y-%m-%d %H:%M"
    )


# ==============================
# SAFE FILE WRITE
# ==============================

def atomic_write(file_path, write_content):

    with LOCK:

        DATA_DIR.mkdir(
            parents=True,
            exist_ok=True
        )

        temp_path = None

        try:

            with NamedTemporaryFile(

                mode="w",

                encoding="utf-8",

                newline="",

                dir=DATA_DIR,

                delete=False

            ) as file:

                temp_path = Path(file.name)

                write_content(file)

                file.flush()

                os.fsync(file.fileno())

            os.replace(temp_path, file_path)

        finally:

            if temp_path and temp_path.exists():

                temp_path.unlink()


# ==============================
# CSV OPERATIONS
# ==============================

def write_csv(file_path, fields, rows):

    def write_content(file):

        writer = csv.DictWriter(
            file,
            fieldnames=fields
        )

        writer.writeheader()

        writer.writerows(rows)

    atomic_write(file_path, write_content)


def read_csv(file_path):

    with LOCK:

        with open(

            file_path,

            mode="r",

            newline="",

            encoding="utf-8"

        ) as file:

            return list(csv.DictReader(file))


# ==============================
# INITIALIZE STORAGE
# ==============================

def initialize_storage():

    with LOCK:

        DATA_DIR.mkdir(
            parents=True,
            exist_ok=True
        )

        if not USERS_FILE.exists():

            write_csv(
                USERS_FILE,
                USER_FIELDS,
                []
            )

        if not REQUIREMENTS_FILE.exists():

            write_csv(
                REQUIREMENTS_FILE,
                REQUIREMENT_FIELDS,
                []
            )

        if not SEQUENCE_FILE.exists():

            highest = highest_requirement_number(
                get_requirements()
            )

            atomic_write(
                SEQUENCE_FILE,
                lambda file: file.write(str(highest))
            )


# ==============================
# USER OPERATIONS
# ==============================

def get_users():

    return read_csv(USERS_FILE)


def save_users(users):

    write_csv(
        USERS_FILE,
        USER_FIELDS,
        users
    )


def generate_user_id(users):

    return max(

        (int(user["id"]) for user in users),

        default=0

    ) + 1


# ==============================
# REQUIREMENT OPERATIONS
# ==============================

def get_requirements():

    return read_csv(REQUIREMENTS_FILE)


def save_requirements(requirements):

    write_csv(
        REQUIREMENTS_FILE,
        REQUIREMENT_FIELDS,
        requirements
    )


def highest_requirement_number(requirements):

    numbers = []

    for row in requirements:

        req_id = row["req_id"]

        if req_id.startswith("R") and req_id[1:].isdigit():

            numbers.append(int(req_id[1:]))

    return max(numbers, default=0)


def generate_requirement_ids(requirements, count):

    with LOCK:

        last_number = int(
            SEQUENCE_FILE.read_text(
                encoding="utf-8"
            ).strip()
        )

        last_number = max(

            last_number,

            highest_requirement_number(requirements)
        )

        ids = [

            f"R{number:03d}"

            for number in range(

                last_number + 1,

                last_number + count + 1
            )
        ]

        atomic_write(

            SEQUENCE_FILE,

            lambda file: file.write(
                str(last_number + count)
            )
        )

        return ids