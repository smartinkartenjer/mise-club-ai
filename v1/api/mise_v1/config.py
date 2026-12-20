import os
from datetime import datetime
from zoneinfo import ZoneInfo

SYD = ZoneInfo("Australia/Sydney")

DATABASE_URL = os.environ.get(
    "MISE_DATABASE_URL", "postgresql+psycopg://mise:mise@localhost:5440/mise_v1"
)
SECRET_KEY = os.environ.get("MISE_SECRET_KEY", "dev-only-change-me")

# The demo runs on a fixed clock so the story is always the same:
# Monday 4 Jan 2027, 10am, cut-off day for the Thursday 7 Jan delivery.
DEFAULT_DEMO_NOW = datetime(2027, 1, 4, 10, 0, tzinfo=SYD)

DEMO_PASSWORD = "mise-demo"
