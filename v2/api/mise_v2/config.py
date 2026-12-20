import os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

SYD = ZoneInfo("Australia/Sydney")


def _load_dotenv() -> None:
    """Read v2/api/.env (git-ignored) for secrets such as ANTHROPIC_API_KEY.
    A key in this file beats one set shell-wide, so the project can use its own."""
    path = Path(__file__).resolve().parent.parent / ".env"
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if value:
            os.environ[key] = value


_load_dotenv()

# Members' chats must never leave the app for a tracing service unless deliberately allowed.
if os.environ.get("MISE_ALLOW_TRACING") != "1":
    for _k in ("LANGSMITH_TRACING", "LANGCHAIN_TRACING_V2", "LANGCHAIN_TRACING"):
        os.environ[_k] = "false"

DATABASE_URL = os.environ.get(
    "MISE_DATABASE_URL", "postgresql+psycopg://mise:mise@localhost:5441/mise_v2"
)
SECRET_KEY = os.environ.get("MISE_SECRET_KEY", "dev-only-change-me")

# The demo runs on a fixed clock so the story is always the same:
# Monday 4 Jan 2027, 10am, cut-off day for Wednesday 6 January's dinners.
DEFAULT_DEMO_NOW = datetime(2027, 1, 4, 10, 0, tzinfo=SYD)

DEMO_PASSWORD = "mise-demo"

# ---------------------------------------------------------------- AI (v2)

# Haiku 5.5 runs the member chat: in the chat_scenarios eval it matched Sonnet 5.5 (20/20 vs 19/20)
# at about 1/18 of the cost. Sonnet 5.5 runs the kitchen agent (once a night, more numbers to weigh).
# Haiku also does the light jobs: chat summaries, complaint tags, win-back drafts.
MODEL_CHAT = os.environ.get("MISE_MODEL_CHAT", "claude-haiku-5-5")
MODEL_MAIN = os.environ.get("MISE_MODEL_MAIN", "claude-sonnet-5-5")
MODEL_LIGHT = os.environ.get("MISE_MODEL_LIGHT", "claude-haiku-5-5")

# US dollars per million tokens (input, output), for the cost log and the CEO page.
PRICES_PER_MTOK = {
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-opus-5-5": (4.00, 20.00),
}

# Hard stop: no more AI calls once this much has been spent today (real clock, Sydney).
DAILY_AI_BUDGET_USD = float(os.environ.get("MISE_DAILY_AI_BUDGET_USD", "5"))

# Embeddings for searching past chats: small, local and free. Swap with MISE_EMBED_MODEL.
EMBED_MODEL = os.environ.get("MISE_EMBED_MODEL", "BAAI/bge-small-en-v1.5")
EMBED_DIM = 384


def ai_enabled() -> bool:
    """MISE_NO_AI=1 switches Claude off even with a key set (the tests use it: they never call the API)."""
    return bool(os.environ.get("ANTHROPIC_API_KEY")) and os.environ.get("MISE_NO_AI") != "1"
