"""The local user profile (onboarding + Settings) and the GitHub token.

- data/profile.json : who the user is and how they like to work (name, 3D experience, what they make,
                      preferred styles, tools, speed-vs-quality priority, free notes), a ready-made
                      `preferences` string the chat agent reads, whether onboarding is done, and the GitHub
                      username. Works without MongoDB and is kept apart from chat history on purpose:
                      deleting chats never touches the profile.
- GitHub token      : the operating system's password store via `keyring`
                      (Windows Credential Manager, macOS Keychain). Never in .env, MongoDB or a file.

Profiles from older versions are upgraded in place: the fields that never helped the agent (email,
organization, role) are dropped and `preferences` is generated from what is left. Name and experience
level are the only required fields; everything else is optional.
"""
import json
import os
import threading
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)
PROFILE = DATA / "profile.json"
_lock = threading.RLock()

SCHEMA_VERSION = 3
KEYRING_SERVICE = "3d-mania"
KEYRING_USER = "github-token"
_memory_token: dict | None = None  # fallback when no password store is available (lost on restart)

EXPERIENCE_LEVELS = ("beginner", "intermediate", "advanced")
PRIORITIES = ("speed", "balanced", "quality")
LIST_FIELDS = ("interests", "styles", "tools")  # lists of short labels (chips + "something else")
REQUIRED = ("name", "experience")
USER_FIELDS = ("name", "experience", "interests", "styles", "tools", "priority", "notes")
SYSTEM_FIELDS = ("setup_done", "github_login", "last_repo")
LEGACY_FIELDS = ("email", "organization", "role")  # collected by older versions, never used: removed on save
LIMITS = {"name": 60, "notes": 200}
MAX_ITEMS, MAX_ITEM_LEN = 10, 40
LIST_LABELS = {"interests": "Interests", "styles": "Styles", "tools": "Tools"}

# --- the `preferences` string: plain sentences the chat agent reads on every message ---
# Kept short on purpose (it costs tokens each turn). Style words are NOT explained here: the system prompt
# in llm.py says how to use them.
EXPERIENCE_HINTS = {
    "beginner": "Beginner at 3D: use plain words and no jargon, and pick technical settings yourself.",
    "intermediate": "Has made a few 3D models: light technical terms are fine, explain settings only if asked.",
    "advanced": "Advanced 3D user: be brief and technical, poly counts and texture sizes can be discussed directly.",
}
PRIORITY_HINTS = {
    "speed": "Prefers speed over polish: lean towards the fast model and smaller textures when unsure.",
    "balanced": "Wants a balance of speed and quality.",
    "quality": "Prefers quality over speed: lean towards the standard or high model and fine detail.",
}
PREF_ITEMS, PREF_MAX = 6, 800  # most labels of one kind put in the string, and a hard cap on its length


class ProfileError(ValueError):
    """Validation failed. `errors` maps field -> message for the form."""

    def __init__(self, errors: dict[str, str]):
        super().__init__("; ".join(errors.values()))
        self.errors = errors


# ---------- read / write ----------
def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _read_raw() -> dict:
    if not PROFILE.exists():
        return {}
    # A read error (file locked by antivirus / OneDrive for a moment) is NOT corruption: let it raise, so
    # nothing treats the user as new or overwrites their profile. Retrying a moment later works.
    for attempt in range(3):
        try:
            text = PROFILE.read_text(encoding="utf-8")
            break
        except FileNotFoundError:
            return {}
        except OSError:
            if attempt == 2:
                raise
            time.sleep(0.2)
    try:
        p = json.loads(text)
        if not isinstance(p, dict):
            raise ValueError("profile.json is not a JSON object")
        return p
    except ValueError as e:
        # Keep the damaged file instead of silently overwriting it with an empty profile on the next save.
        bad = PROFILE.with_name(f"profile.corrupt-{int(time.time())}.json")
        try:
            PROFILE.replace(bad)
            print(f"[profile] {PROFILE} could not be read ({e}); moved it to {bad.name}")
        except OSError:
            print(f"[profile] {PROFILE} could not be read: {e}")
        return {}


def _write_raw(p: dict):
    """Atomic: a crash or power cut mid-write never leaves a half-written profile."""
    tmp = PROFILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(p, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, PROFILE)


def _list(v) -> list[str]:
    if isinstance(v, str):
        v = v.split(",")
    return [str(x).strip() for x in (v or []) if str(x).strip()]


def build_preferences(p: dict) -> str:
    """One compact paragraph describing how this user likes to work, built from their saved fields.
    Regenerated on every save, so it can never drift from the form."""
    parts = [EXPERIENCE_HINTS.get(p.get("experience"), "")]
    if p.get("interests"):
        parts.append("Usually makes: " + ", ".join(p["interests"][:PREF_ITEMS]) + ".")
    if p.get("styles"):
        parts.append("Favourite styles: " + ", ".join(p["styles"][:PREF_ITEMS]) + ".")
    if p.get("tools"):
        parts.append("Uses the models in: " + ", ".join(p["tools"][:PREF_ITEMS]) + ".")
    parts.append(PRIORITY_HINTS.get(p.get("priority"), ""))
    if p.get("notes"):
        parts.append("Their own note: " + p["notes"].rstrip(".") + ".")
    text = " ".join(x for x in parts if x)
    if len(text) > PREF_MAX:  # cut at a word boundary, never mid-word
        text = text[:PREF_MAX].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    return text


def _shape(p: dict) -> dict:
    out = {
        "name": p.get("name") or "",
        "experience": p.get("experience") if p.get("experience") in EXPERIENCE_LEVELS else "",
        **{f: _list(p.get(f)) for f in LIST_FIELDS},
        "priority": p.get("priority") if p.get("priority") in PRIORITIES else "",
        "notes": " ".join(str(p.get("notes") or "").split()),
        "github_login": p.get("github_login"),
        "last_repo": p.get("last_repo"),
        "created_at": p.get("created_at"),
        "updated_at": p.get("updated_at"),
        "is_new": not p,  # nothing on disk yet: a first-time user
    }
    out["preferences"] = build_preferences(out) if p else ""
    out["missing"] = [f for f in REQUIRED if not out[f]]
    out["complete"] = not out["missing"]
    # `setup_done` used to mean "onboarding finished". It now also requires the required fields,
    # so a profile from the old name-only onboarding is asked for the missing information.
    out["setup_done"] = bool(p.get("setup_done")) and out["complete"]
    return out


def _upgrade(p: dict) -> dict:
    """Bring a profile written by an older version up to the current layout (in memory)."""
    for k in LEGACY_FIELDS:
        p.pop(k, None)
    shaped = _shape(p)
    for f in USER_FIELDS:
        if f in shaped and f in p:
            p[f] = shaped[f]
    p["preferences"] = shaped["preferences"]
    p["schema_version"] = SCHEMA_VERSION
    return p


def get() -> dict:
    with _lock:
        raw = _read_raw()
        if raw and (raw.get("schema_version") != SCHEMA_VERSION or "preferences" not in raw):
            try:  # one-time upgrade of an older profile.json; a failed write just retries next time
                raw = _upgrade(raw)
                _write_raw(raw)
            except OSError as e:
                print(f"[profile] could not upgrade {PROFILE.name}: {e}")
        return _shape(raw)


def update(**fields) -> dict:
    """Low-level write of already-validated values (also used for GitHub login / last repo)."""
    with _lock:
        p = _read_raw()
        allowed = USER_FIELDS + SYSTEM_FIELDS
        p.update({k: v for k, v in fields.items() if k in allowed})
        _upgrade(p)  # drops legacy fields, regenerates `preferences`, sets schema_version
        p.setdefault("created_at", _now())
        if any(k in USER_FIELDS for k in fields):
            p["updated_at"] = _now()
        _write_raw(p)
        return _shape(p)


# ---------- validation ----------
def _text(value, field: str, errors: dict, required: bool = False) -> str:
    if value is None:
        value = ""
    if not isinstance(value, str):
        errors[field] = "Must be text."
        return ""
    value = " ".join(value.split())  # trims and collapses whitespace, drops newlines/tabs
    if any(unicodedata.category(c)[0] == "C" for c in value):
        errors[field] = "Contains characters that aren't allowed."
    elif required and not value:
        errors[field] = "This field is required."
    elif len(value) > LIMITS[field]:
        errors[field] = f"Keep it under {LIMITS[field]} characters."
    return value


def clean_name(name: str) -> str:
    return " ".join(str(name or "").split())[:LIMITS["name"]]


def validate(body: dict, partial: bool = True) -> dict:
    """Checks the user-editable fields present in `body` (all of them when partial=False).
    Returns the cleaned values or raises ProfileError."""
    errors: dict[str, str] = {}
    out: dict = {}
    fields = [f for f in USER_FIELDS if f in body] if partial else list(USER_FIELDS)

    for f in fields:
        v = body.get(f)
        if f == "name":
            v = _text(v, f, errors, required=True)
            if f not in errors:
                if len(v) < 2:
                    errors[f] = "Please enter at least 2 characters."
                elif not any(c.isalpha() for c in v):
                    errors[f] = "A name needs at least one letter."
                elif any(not (c.isalpha() or c in " .'-" or unicodedata.category(c) == "Mn") for c in v):
                    errors[f] = "Use letters, spaces, apostrophes, dots or hyphens only."
        elif f == "notes":
            v = _text(v, f, errors)
        elif f in LIST_FIELDS:
            if v is None or v == "":
                v = []
            if isinstance(v, str):
                v = v.split(",")
            if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
                errors[f] = f"{LIST_LABELS[f]} must be a list of words."
                continue
            seen, clean = set(), []
            for x in v:
                x = " ".join(x.split())
                if not x or x.lower() in seen:
                    continue
                if len(x) > MAX_ITEM_LEN or any(unicodedata.category(c)[0] == "C" for c in x):
                    errors[f] = f"Each item must be under {MAX_ITEM_LEN} characters."
                    break
                seen.add(x.lower())
                clean.append(x)
            if len(clean) > MAX_ITEMS:
                errors[f] = f"Pick at most {MAX_ITEMS}."
            v = clean
        elif f == "experience":
            v = str(v or "").strip().lower()
            if v not in EXPERIENCE_LEVELS:
                errors[f] = "Choose Beginner, Intermediate or Advanced."
        elif f == "priority":
            v = str(v or "").strip().lower()
            if v and v not in PRIORITIES:
                errors[f] = "Choose speed, balanced or quality."
        out[f] = v
    if errors:
        raise ProfileError(errors)
    return out


def save(body: dict, finish: bool = False) -> dict:
    """Validate and store user fields. finish=True marks onboarding done, which needs every required field."""
    with _lock:
        fields = validate(body, partial=True)
        if finish:
            merged = {**get(), **fields}
            missing = {f: "This field is required." for f in REQUIRED if not merged.get(f)}
            if missing:
                raise ProfileError(missing)
            fields["setup_done"] = True
        return update(**fields)


def summary_for_ai(p: dict | None = None) -> str:
    """The user line of the chat agent's context: name + the generated preferences paragraph."""
    p = p or get()
    line = f"user's name: {p['name'] or 'unknown'}"
    if p.get("preferences"):
        line += f"; user's saved preferences: {p['preferences']}"
    return line


# ---------- token ----------
def save_token(token: dict) -> bool:
    """Returns True if stored in the OS password store, False if only kept in memory."""
    global _memory_token
    _memory_token = token
    try:
        import keyring
        keyring.set_password(KEYRING_SERVICE, KEYRING_USER, json.dumps(token))
        return True
    except Exception as e:  # no keyring package or no backend (some Linux setups)
        print("[profile] keyring unavailable, the GitHub token is kept in memory only:", e)
        return False


def load_token() -> dict | None:
    if _memory_token:
        return _memory_token
    try:
        import keyring
        raw = keyring.get_password(KEYRING_SERVICE, KEYRING_USER)
        return json.loads(raw) if raw else None
    except Exception:
        return None


def delete_token():
    global _memory_token
    _memory_token = None
    try:
        import keyring
        keyring.delete_password(KEYRING_SERVICE, KEYRING_USER)
    except Exception:
        pass
