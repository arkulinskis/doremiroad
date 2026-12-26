"""What lifetime access means in THIS app (Lifetime.py is the same in every app; this file is the app's own).

    APP_NAME   shown on the offer and on the Stripe receipt
    FREE       what everyone gets (shown on the offer, so people see what they keep)
    PAID       what the one-time price unlocks (shown on the offer); keep each line short
    PRICE      the one-time price in US dollars
    CAPS       fair-use limits for lifetime buyers per month, e.g. {"scans": 20} (check with Lifetime.within_cap)
    FREE_CAPS  the same limits for free users, e.g. {"scans": 3}
Written by tools/lifetime_rollout.py from APP_MAKER/money/lifetime/plan.json; edit freely afterwards.
"""
APP_NAME = "Doremi Road"
FREE = [
    "The whole road, all songs, both hands and every game",
    "The hard bar loop, your own microphone, diary and duets",
    "A teacher's studio with 3 students, 1 piece of your own and 1 recital of 6 players",
]
PAID = [
    "A studio with up to 40 students on one screen",
    "Up to 60 pieces of your own for your students",
    "Up to 5 recital pages at a time, with 30 pieces each",
]
PRICE = 49
CAPS = {}
FREE_CAPS = {}

# The studio's numbers (server_code/Studio.py, Recitals.py): what everybody has, and what the one-time price gives.
STUDIO_FREE = {"students": 3, "pieces": 1, "recitals": 1, "items": 6}
STUDIO_FULL = {"students": 40, "pieces": 60, "recitals": 5, "items": 30}
