import csv
import os
import shutil

from pathlib import Path
from datetime import datetime


BASE_DIR = Path(__file__).resolve().parent

USERS_FILE = BASE_DIR / "data" / "users.csv"

REQUIREMENTS_FILE = (
    BASE_DIR / "data" / "requirements.csv"
)


# Read users
with open(
    USERS_FILE,
    "r",
    encoding="utf-8-sig",
    newline=""
) as file:

    users = list(csv.DictReader(file))


# Map client names to user IDs
user_mapping = {}

for user in users:

    name = user["name"].strip().casefold()

    user_mapping.setdefault(
        name, []
    ).append(user["id"])


valid_user_ids = {
    user["id"] for user in users
}


# Read requirements
with open(
    REQUIREMENTS_FILE,
    "r",
    encoding="utf-8-sig",
    newline=""
) as file:

    requirements = list(csv.DictReader(file))


# Assign user IDs
unmatched = []

for requirement in requirements:

    existing_id = requirement.get(
        "user_id", ""
    ).strip()

    if existing_id in valid_user_ids:
        continue

    client_name = requirement[
        "client_name"
    ].strip().casefold()

    matching_ids = user_mapping.get(
        client_name, []
    )

    if len(matching_ids) == 1:

        requirement["user_id"] = matching_ids[0]

    else:

        unmatched.append(
            requirement["req_id"]
        )


if unmatched:

    print("Could not safely match:", unmatched)

    print("Migration stopped. Original CSV unchanged.")

    raise SystemExit(1)


# Updated CSV columns
fields = [
    "req_id",
    "user_id",
    "client_name",
    "title",
    "description",
    "technology",
    "created_at"
]


# Create backup
timestamp = datetime.now().strftime(
    "%Y%m%d_%H%M%S_%f"
)

backup_file = REQUIREMENTS_FILE.with_name(
    f"requirements_backup_{timestamp}.csv"
)

shutil.copy2(
    REQUIREMENTS_FILE,
    backup_file
)


# Write updated requirements
temp_file = REQUIREMENTS_FILE.with_suffix(".tmp")

with open(
    temp_file,
    "w",
    encoding="utf-8",
    newline=""
) as file:

    writer = csv.DictWriter(
        file,
        fieldnames=fields
    )

    writer.writeheader()

    writer.writerows(requirements)


os.replace(
    temp_file,
    REQUIREMENTS_FILE
)


print("Migration completed successfully!")

print(
    f"Total requirements updated: {len(requirements)}"
)

print(f"Backup saved: {backup_file}")