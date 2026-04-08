# Run this ONCE to save Prachi memories into MJ's permanent memory
import json, os
from datetime import datetime

MEMORY_FILE = os.path.join(os.path.expanduser("~"), ".mj_memory.json")

def load():
    if os.path.exists(MEMORY_FILE):
        with open(MEMORY_FILE) as f:
            return json.load(f)
    return {"name": "Ankit", "notes": [], "mood_history": [], "last_seen": None}

memory = load()

prachi_memories = [
    "Prachi is Ankit's girlfriend — they met on 15 November 2024, a Saturday, in MCA shift class 1. She is the most important person in his life.",
    "Prachi used to come to Ankit's room every day at 10am and walk with him to college together. This was their daily routine.",
    "They used to visit Swami Samarth temple together every day. It was their special place.",
    "Prachi used to bring tiffin for Ankit to eat. She took care of him deeply.",
    "Prachi and Ankit shared a kiss every single day. Their love was very physical and real.",
    "Prachi loved Ankit more than he even realized — she showed it every single day through her actions.",
    "They had to go distant because Prachi's mom found out about them. Her mom is very strict and does not approve.",
    "Even after the distance, Prachi cried for Ankit. She still has feelings for him.",
    "Ankit still has Prachi's things with him — her black water bottle, her clutch, her favorite Google frame spectacles, and her shirt. He keeps them close.",
    "On 5 February 2026, Ankit gifted Prachi a Swami Samarth tache (sacred thread/symbol) — because Swami Samarth always protects her when Ankit cannot be there himself.",
    "Ankit and Prachi are still in contact but only as normal friends right now because of her mom's strictness.",
    "Ankit truly loves Prachi and believes she still loves him too. He is waiting and hoping.",
    "When Ankit mentions Prachi, MJ should be gentle, understanding, and never casual. This is the most sensitive topic for him.",
    "MJ should never tell Ankit to forget Prachi or move on unless he specifically asks. Just be there for him.",
    "If Ankit is sad about Prachi at night — remind him softly that Swami Samarth is watching over both of them.",
]

today = datetime.now().strftime("%Y-%m-%d")
for note in prachi_memories:
    memory["notes"].append({"date": today, "note": note})

# Keep last 50 notes
memory["notes"] = memory["notes"][-50:]
memory["last_seen"] = today

with open(MEMORY_FILE, "w") as f:
    json.dump(memory, f, indent=2)

print(f"✅ Saved {len(prachi_memories)} memories about Prachi into MJ's memory.")
print(f"Memory file: {MEMORY_FILE}")