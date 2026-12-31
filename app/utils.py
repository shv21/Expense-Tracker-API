import csv
from datetime import datetime, date
from pathlib import Path
from typing import List, Dict, Any, Optional

from app.config import CSV_COLUMNS, CSV_FILE, csv_lock, initialize_csv_file


def get_current_csv_file() -> Path:
    """Returns the initialized CSV file path."""
    return initialize_csv_file()


def read_all_records(file_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """
    Safely read all expense records from the CSV file.
    Returns a list of dicts with properly typed fields:
      - id: int
      - title: str
      - amount: float
      - category: str
      - date: str (YYYY-MM-DD)
      - notes: str
    Handles empty files, malformed rows, and missing files gracefully.
    """
    target = file_path or get_current_csv_file()

    with csv_lock:
        if not target.exists() or target.stat().st_size == 0:
            return []

        records: List[Dict[str, Any]] = []
        try:
            with target.open("r", encoding="utf-8", newline="") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    # Skip empty or malformed rows
                    if not row or not row.get("id"):
                        continue
                    try:
                        record_id = int(row["id"].strip())
                        amount = round(float(row["amount"].strip()), 2)
                        title = row.get("title", "").strip()
                        category = row.get("category", "").strip().title()
                        date_str = row.get("date", "").strip()
                        # validate date format
                        datetime.strptime(date_str, "%Y-%m-%d")
                        notes = row.get("notes", "").strip()

                        records.append({
                            "id": record_id,
                            "title": title,
                            "amount": amount,
                            "category": category,
                            "date": date_str,
                            "notes": notes,
                        })
                    except (ValueError, KeyError, TypeError):
                        # Gracefully ignore damaged rows rather than crashing
                        continue
        except Exception as e:
            # Re-raise as standard exception without filesystem paths
            raise RuntimeError(f"Unable to read expense data store: {str(e)}")

        return records


def write_all_records(records: List[Dict[str, Any]], file_path: Optional[Path] = None) -> None:
    """
    Safely write all expense records to the CSV file, replacing existing content.
    Guarantees column order and thread safety.
    """
    target = file_path or get_current_csv_file()

    with csv_lock:
        target.parent.mkdir(parents=True, exist_ok=True)
        # Write to temporary file first, then replace for atomic-like safety
        temp_file = target.with_suffix(".tmp")
        try:
            with temp_file.open("w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
                writer.writeheader()
                for rec in records:
                    row_data = {
                        "id": rec["id"],
                        "title": rec["title"],
                        "amount": rec["amount"],
                        "category": rec["category"],
                        "date": rec["date"] if isinstance(rec["date"], str) else rec["date"].isoformat(),
                        "notes": rec.get("notes", "") or "",
                    }
                    writer.writerow(row_data)

            temp_file.replace(target)
        except Exception as e:
            if temp_file.exists():
                try:
                    temp_file.unlink()
                except OSError:
                    pass
            raise RuntimeError(f"Unable to persist expense data: {str(e)}")


def append_record(record: Dict[str, Any], file_path: Optional[Path] = None) -> None:
    """
    Safely append a single expense record to the CSV file.
    """
    target = file_path or get_current_csv_file()

    with csv_lock:
        # Check if file has header
        has_header = target.exists() and target.stat().st_size > 0
        with target.open("a", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
            if not has_header:
                writer.writeheader()
            row_data = {
                "id": record["id"],
                "title": record["title"],
                "amount": record["amount"],
                "category": record["category"],
                "date": record["date"] if isinstance(record["date"], str) else record["date"].isoformat(),
                "notes": record.get("notes", "") or "",
            }
            writer.writerow(row_data)


def generate_next_id(records: List[Dict[str, Any]]) -> int:
    """
    Generate a new unique integer ID reliably based on existing records.
    Returns 1 if no records exist.
    """
    if not records:
        return 1
    existing_ids = [r["id"] for r in records if isinstance(r.get("id"), int)]
    return max(existing_ids, default=0) + 1
