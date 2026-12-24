import json
import random
from datetime import datetime, timedelta

def create_synthetic_events():
    random.seed(42)
    events = []
    base_time = datetime(2026, 12, 23, 10, 0, 0)
    

    normal_users = ["user_101", "user_102", "user_103"]
    for i in range(15):
        user = random.choice(normal_users)
        t = base_time + timedelta(minutes=i*10)
        events.append({
            "event_id": f"EVT_{100+i}",
            "timestamp": t.strftime("%Y-%m-%d %H:%M:%S"),
            "user_id": user,
            "type": random.choice(["login", "transaction"]),
            "location": "Noida, IN",
            "device": "Known_Device_A",
            "amount": random.randint(200, 2500),
            "status": "success",
            "is_attack": False
        })

    attack_trail = [
        {"event_id": "EVT_201", "timestamp": "2026-12-23 12:30:00", "user_id": "user_999", "type": "login", "location": "Moscow, RU", "device": "Unknown_Linux", "amount": 0, "status": "failed_password", "is_attack": True},
        {"event_id": "EVT_202", "timestamp": "2026-12-23 12:32:00", "user_id": "user_999", "type": "password_reset", "location": "Moscow, RU", "device": "Unknown_Linux", "amount": 0, "status": "requested", "is_attack": True},
        {"event_id": "EVT_203", "timestamp": "2026-12-23 12:35:00", "user_id": "user_999", "type": "transaction", "location": "Moscow, RU", "device": "Unknown_Linux", "amount": 10, "status": "test_card", "is_attack": True},
        {"event_id": "EVT_204", "timestamp": "2026-12-23 12:37:00", "user_id": "user_999", "type": "transaction", "location": "Moscow, RU", "device": "Unknown_Linux", "amount": 95000, "status": "pending", "is_attack": True}
    ]
    
    events.extend(attack_trail)
    def ev(eid, time, user, kind, loc, dev, amt, attack, status="success"):
        return {"event_id": eid, "timestamp": f"2026-12-23 {time}:00", "user_id": user,
                "type": kind, "location": loc, "device": dev, "amount": amt,
                "status": status, "is_attack": attack}

    events.extend([
        # same attacker device, different user, hidden behind a Noida location
        ev("EVT_301", "12:50", "user_555", "transaction", "Noida, IN", "Unknown_Linux", 4000, True),
        # genuine user travelling
        ev("EVT_302", "13:00", "user_101", "login", "Mumbai, IN", "Known_Device_A", 0, False),
        ev("EVT_303", "13:05", "user_101", "transaction", "Mumbai, IN", "Known_Device_A", 1500, False),
        # genuine large payment
        ev("EVT_304", "13:10", "user_102", "transaction", "Noida, IN", "Known_Device_A", 80000, False),
    ])
    
    with open("events_stream.json", "w") as f:
        json.dump(events, f, indent=4)
    print(f"✅ Total {len(events)} Invent 'events_stream.json' Svae")

if __name__ == "__main__":
    create_synthetic_events()