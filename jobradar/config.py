"""Search settings and the profile used for fit scoring. Edit here, or override with env vars."""
import os
from dataclasses import dataclass, field


def _csv(name, default):
    raw = os.getenv(name, "").strip()
    return [item.strip() for item in raw.split(",") if item.strip()] if raw else list(default)


@dataclass
class Config:
    queries: list = field(default_factory=lambda: _csv("JOBRADAR_QUERIES", [
        "full stack developer", "node js developer", "react developer",
        "mern stack developer", "javascript developer", "vue js developer"]))
    locations: list = field(default_factory=lambda: _csv("JOBRADAR_LOCATIONS", [
        "Mohali", "Chandigarh", "Delhi", "Noida", "Gurgaon"]))
    include_remote: bool = os.getenv("JOBRADAR_REMOTE", "on").strip().lower() != "off"
    max_age_hours: int = int(os.getenv("JOBRADAR_MAX_AGE_HOURS", "24"))
    daily_target: int = int(os.getenv("JOBRADAR_DAILY_TARGET", "7"))
    min_score: int = int(os.getenv("JOBRADAR_MIN_SCORE", "40"))
    experience_years: float = float(os.getenv("JOBRADAR_EXPERIENCE_YEARS", "3"))
    # Skill -> weight. Title hits count double (see scoring).
    skills: dict = field(default_factory=lambda: {
        "react": 14, "node": 14, "javascript": 10, "mern": 12, "vue": 10, "typescript": 6,
        "express": 6, "mongodb": 5, "next.js": 5, "nextjs": 5, "full stack": 10, "fullstack": 10,
        "sql": 3, "postgres": 3, "mysql": 3, "rest": 2, "api": 2})
    avoid_title: list = field(default_factory=lambda: [
        "intern", "trainee", "fresher", "principal", "architect", "director", "head of", "vp ",
        "manager", "cto", "chief", "lead", "sales", "support engineer"])
    avoid_description: list = field(default_factory=lambda: ["unpaid", "commission only"])
