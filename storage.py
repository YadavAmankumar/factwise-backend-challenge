import json
from pathlib import Path
from django.conf import settings
from django.utils import timezone

# This project is used as a small library rather than through ``manage.py``.
# Configure the minimum Django settings needed by ``timezone.now`` so callers
# can use the APIs directly.
if not settings.configured:
    settings.configure(USE_TZ=True, TIME_ZONE="UTC")

BASE_DIR = Path(__file__).resolve().parent
DB_DIR = BASE_DIR / "db"
DB_DIR.mkdir(exist_ok=True)


def now():
    return timezone.now().isoformat()


def read_data(filename):
    path = DB_DIR / filename
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def write_data(filename, data):
    path = DB_DIR / filename
    temporary_path = path.with_suffix(".tmp")
    with temporary_path.open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False)
    temporary_path.replace(path)


def parse_request(request):
    try:
        data = json.loads(request)
    except (TypeError, json.JSONDecodeError) as exc:
        raise ValueError("Request must be a valid JSON string") from exc

    if not isinstance(data, dict):
        raise ValueError("Request must contain a JSON object")

    return data


def require_text(data, field, max_length, required=True):
    value = data.get(field)

    if value is None and not required:
        return ""

    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")

    value = value.strip()

    if len(value) > max_length:
        raise ValueError(f"{field} must be at most {max_length} characters")

    return value


def require_id(data, field="id"):
    value = data.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")
    return value
