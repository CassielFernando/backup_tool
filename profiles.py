"""Profile persistence — stored in %USERPROFILE%/.backup_tool/profiles.json"""

import json
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path

PROFILES_PATH = Path.home() / ".backup_tool" / "profiles.json"


@dataclass
class Profile:
    name: str
    extensions: list[str]
    destination: str
    id: str = field(default="")

    def __post_init__(self) -> None:
        if not self.id:
            self.id = uuid.uuid4().hex[:8]
        self.extensions = _normalize_exts(self.extensions)

    @property
    def extensions_display(self) -> str:
        return "  ".join(self.extensions) if self.extensions else "(todas)"


def _normalize_exts(raw: list[str]) -> list[str]:
    result = []
    for e in raw:
        e = e.strip().lower()
        if not e:
            continue
        result.append(e if e.startswith(".") else f".{e}")
    return result


def load() -> list[Profile]:
    if not PROFILES_PATH.exists():
        return []
    try:
        data = json.loads(PROFILES_PATH.read_text(encoding="utf-8"))
        return [Profile(**p) for p in data]
    except Exception:
        return []


def save(profiles: list[Profile]) -> None:
    PROFILES_PATH.parent.mkdir(parents=True, exist_ok=True)
    PROFILES_PATH.write_text(
        json.dumps([asdict(p) for p in profiles], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
