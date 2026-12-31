from pathlib import Path
import os
import csv
import threading

# Root and data directory configuration
PROJECT_DIR = Path(__file__).resolve().parent.parent
# On Vercel the project filesystem is read-only, so use writable /tmp instead.
# Note: /tmp is ephemeral and data may reset between cold starts.
if os.environ.get("VERCEL"):
    DEFAULT_DATA_DIR = Path("/tmp/expense_tracker_data")
else:
    DEFAULT_DATA_DIR = PROJECT_DIR / "data"

# Allow custom data directory via environment variable (useful for testing and containerization)
DATA_DIR = Path(os.environ.get("EXPENSE_DATA_DIR", str(DEFAULT_DATA_DIR)))
CSV_FILE = Path(os.environ.get("EXPENSE_CSV_FILE", str(DATA_DIR / "expenses.csv")))

CSV_COLUMNS = ["id", "title", "amount", "category", "date", "notes"]

# Thread lock for thread-safe concurrent CSV read/write operations
csv_lock = threading.Lock()

# Configurable CORS origins
CORS_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]


def initialize_csv_file(custom_file_path: Path | None = None) -> Path:
    """
    Ensure the data folder and CSV file exist with the required headers.
    Guarantees thread safety and preserves existing records.
    """
    target_file = custom_file_path or CSV_FILE
    target_dir = target_file.parent
    target_dir.mkdir(parents=True, exist_ok=True)

    with csv_lock:
        if not target_file.exists() or target_file.stat().st_size == 0:
            with target_file.open("w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(CSV_COLUMNS)

    return target_file
