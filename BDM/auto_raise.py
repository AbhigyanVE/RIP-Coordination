# Dummy BDMs/TLs with the matching technology raise hands on open requirements, with random delays.
import random, time
import store, cam_client

bdms = store.read("bdms.csv")
for r in cam_client.get_requirements():
    if r["status"] != "open":
        continue
    matching = [b for b in bdms if b["technology"] == r["technology"] and b["bdm_id"] not in r["raised_by"]]
    for b in random.sample(matching, min(len(matching), random.randint(2, 5))):
        time.sleep(random.uniform(0.2, 1.5))
        cam_client.raise_hand(r["req_id"], b["bdm_id"])
        print(f"{b['bdm_id']} ({b['role']}, {r['technology']}) raised hand on {r['req_id']}")
