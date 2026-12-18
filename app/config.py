"""Configuration from environment; never commit or print demo tokens."""
import os
from dataclasses import dataclass, field
from dotenv import load_dotenv

IDENTITIES = {
    f"{company.lower()}_{role}": (company, role)
    for company in ("Alder", "Birch")
    for role in ("feed", "operations", "finance")
}

@dataclass(frozen=True)
class Settings:
    database_url: str = field(repr=False)
    tokens: dict[str, str] = field(repr=False)

    def __post_init__(self):
        if not self.database_url:
            raise ValueError("DATABASE_URL is required")
        if set(self.tokens) != set(IDENTITIES):
            raise ValueError("All six demo credentials are required")
        if any(len(token) < 24 for token in self.tokens.values()):
            raise ValueError("Use generated random credentials (at least 24 characters)")
        if len(set(self.tokens.values())) != len(IDENTITIES):
            raise ValueError("Each identity requires a distinct credential")

    @classmethod
    def from_env(cls):
        load_dotenv()
        return cls(os.getenv("DATABASE_URL", ""), {
            name: os.getenv(f"TOKEN_{name.upper()}", "") for name in IDENTITIES
        })
