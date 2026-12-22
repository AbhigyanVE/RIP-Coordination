import csv
import os
import shutil

from pathlib import Path
from datetime import datetime


BASE_DIR = Path(__file__).resolve().parent

CSV_FILE = BASE_DIR / "data" / "requirements.csv"


ALLOWED_TECHNOLOGIES = {
    "PHP",
    "Java",
    "AI",
    "Python",
    ".NET",
    "React",
    "Mobile",
    "Other"
}


FIELDS = [
    "req_id",
    "user_id",
    "client_name",
    "title",
    "description",
    "primary_technology",
    "technology",
    "created_at"
]


def identify_primary_technology(technology):

    first_skill = (
        technology.split(",")[0]
        .strip()
        .casefold()
    )

    mapping = {
        "php": "PHP",
        "laravel": "PHP",
        "wordpress": "PHP",

        "java": "Java",
        "spring boot": "Java",

        "ai": "AI",
        "artificial intelligence": "AI",
        "openai": "AI",
        "machine learning": "AI",

        "python": "Python",
        "django": "Python",
        "fastapi": "Python",
        "flask": "Python",

        ".net": ".NET",
        "asp.net": ".NET",
        "asp.net core": ".NET",
        "c#": ".NET",

        "react": "React",
        "react.js": "React",
        "reactjs": "React",

        "mobile": "Mobile",
        "flutter": "Mobile",
        "android": "Mobile",
        "kotlin": "Mobile",
        "react native": "Mobile",
        "ios": "Mobile",
        "swift": "Mobile"
    }

    return mapping.get(first_skill, "Other")


with open(
    CSV_FILE,
    "r",
    encoding="utf-8-sig",
    newline=""
) as file:

    reader = csv.DictReader(file)

    expected_old_fields = [
        field for field in FIELDS
        if field != "primary_technology"
    ]

    if reader.fieldnames not in [
        expected_old_fields,
        FIELDS
    ]:
        raise RuntimeError(
            "Unexpected CSV structure."
        )

    requirements = list(reader)


for requirement in requirements:

    existing = requirement.get(
        "primary_technology",
        ""
    )

    if existing not in ALLOWED_TECHNOLOGIES:

        requirement["primary_technology"] = (
            identify_primary_technology(
                requirement["technology"]
            )
        )


timestamp = datetime.now().strftime(
    "%Y%m%d_%H%M%S_%f"
)

backup = CSV_FILE.with_name(
    f"requirements_backup_{timestamp}.csv"
)

shutil.copy2(CSV_FILE, backup)

temp_file = CSV_FILE.with_suffix(".tmp")


with open(
    temp_file,
    "w",
    encoding="utf-8",
    newline=""
) as file:

    writer = csv.DictWriter(
        file,
        fieldnames=FIELDS
    )

    writer.writeheader()

    writer.writerows(requirements)


os.replace(temp_file, CSV_FILE)


print("Migration completed successfully.")

print(
    f"Requirements updated: {len(requirements)}"
)

print(
    "Review the generated primary technologies "
    "before enabling BDM routing."
)