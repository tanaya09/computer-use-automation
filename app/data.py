"""
Fake member data for the local banking app.
This is intentionally deterministic (fixed, hardcoded) so that
discovery and replay runs are reproducible.
"""

MEMBERS = {
    "10001": {
        "name": "Aditya Kumar",
        "checking": 1000.00,
        "savings": 4500.00,
    },
    "10002": {
        "name": "Emily Warner",
        "checking": 2000.00,
        "savings": 7200.00,
    },
    "10003": {
        "name": "David Brown",
        "checking": 500.00,
        "savings": 2100.00,
    },
    "10004": {
        "name": "Nandini Das",
        "checking": 1500.00,
        "savings": 3000.00,
    },
}

# Member ID 99999 is intentionally NOT in the dict above.
# This lets us test the "member not found" business outcome
# (a legitimate result, not a crash) during replay error testing.

# Fake login credentials for the "bank employee" using the automation.
VALID_USERNAME = "testuser"
VALID_PASSWORD = "testpass123"