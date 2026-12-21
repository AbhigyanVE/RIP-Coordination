import csv, os
from datetime import datetime

DATA = os.path.join(os.path.dirname(__file__), "data")

def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def read(name):
    with open(os.path.join(DATA, name), newline="") as f:
        return list(csv.DictReader(f))

def append(name, row):
    path = os.path.join(DATA, name)
    with open(path, newline="") as f:
        fields = next(csv.reader(f))
    with open(path, "a", newline="") as f:
        csv.DictWriter(f, fieldnames=fields).writerow(row)

def write(name, rows):
    path = os.path.join(DATA, name)
    with open(path, newline="") as f:
        fields = next(csv.reader(f))
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

def next_id(name, prefix):
    return f"{prefix}{len(read(name)) + 1:03}"
