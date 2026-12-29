from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class Job:
    source: str
    source_id: str
    title: str
    company: str
    location: str
    url: str
    posted_at: Optional[datetime]          # timezone-aware, or None when the source gives no date
    description: str = ""
    salary: str = ""
    remote: bool = False
    score: int = 0
    reasons: list = field(default_factory=list)

    @property
    def key(self):
        return f"{self.source}:{self.source_id}"
