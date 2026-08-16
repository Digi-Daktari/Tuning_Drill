# LEARNER_SCHEMA: the schema where YOUR work is saved (kept separate from
#                    the read-only source data)
#
# Everything below the line is machinery you don't need to edit.
# ============================================================================

# ── The two settings you control ────────────────────────────────────────────

INDUSTRY = "bootcamp_data"     # The dataset to work with. Options include:
                               # bootcamp_data, healthcare, banking, education,
                               # logistics, retail, real_estate, ecommerce,
                               # insurance, hospitality, manufacturing.

LEARNER_SCHEMA = "learner_03"     # Your personal schema. Your saved tables go here,
                               # separate from the source data. Change to a name
                               # that is yours.

# ── Connection machinery (no need to edit below) ─────────────────────────────
import os
import logging
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

# Load the connection string and API keys from your .env file.
load_dotenv()

_DB_URL = os.getenv("DB_URL")
if not _DB_URL:
    raise EnvironmentError(
        "DB_URL not found. Create a .env file in the repository root containing:\n"
        "  DB_URL=postgresql://user:password@host:5432/database\n"
        "See SETUP.md for full instructions."
    )

# pool_pre_ping checks the connection is alive before using it: a small
# production habit that prevents stale-connection errors on hosted databases.
engine = create_engine(_DB_URL, pool_pre_ping=True)

# A shared logger so modules log consistently instead of using bare print().
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("darko")


def verify_connection() -> bool:
    """Test the database connection. Returns True if it works, False otherwise."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        logger.info("Database connection successful.")
        return True
    except Exception as e:
        logger.error(f"Database connection failed: {e}")
        return False


# Running `python config.py` directly performs a connection check.
if __name__ == "__main__":
    verify_connection()
