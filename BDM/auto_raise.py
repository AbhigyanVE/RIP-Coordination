# Dummy BDMs/TLs whose skill matches raise hands on open leads, with random delays.
import random, time
import store, cam_client

bdms = store.read("bdms.csv")
for lead in cam_client.get_leads(status="open"):
    matching = [b for b in bdms if cam_client.matches_tech(b["technology"], lead)]
    for b in random.sample(matching, min(len(matching), random.randint(2, 5))):
        time.sleep(random.uniform(0.2, 1.5))
        try:
            cam_client.raise_hand(lead["lead_id"], b["bdm_id"])
            print(f"{b['bdm_id']} ({b['role']}, {b['technology']}) raised hand on {lead['lead_id']}")
        except cam_client.CamPortalError as e:
            print(f"{b['bdm_id']} skipped {lead['lead_id']}: {e}")
