import os
import json
from dataclasses import dataclass
from typing import List, Dict

@dataclass
class Config:
    # GitHub settings
    GITHUB_TOKEN: str = ""
    GITHUB_REPO: str = "butterfly/crm"  # format: owner/repo
    GITHUB_ENABLED: bool = True

    # Email settings
    EMAIL_ENABLED: bool = True
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    EMAIL_USERNAME: str = ""
    EMAIL_PASSWORD: str = ""
    EMAIL_RECIPIENTS: List[str] = None

    # Database settings
    DB_CONFIG: Dict = None

    # Monitoring settings
    AUTO_CREATE_ISSUES: bool = True
    SEVERITY_THRESHOLD: str = "MEDIUM"  # Only process errors >= this severity

    def __post_init__(self):
        if self.EMAIL_RECIPIENTS is None:
            self.EMAIL_RECIPIENTS = []
        if self.DB_CONFIG is None:
            self.DB_CONFIG = {
                'host': 'localhost',
                'port': 5432,
                'dbname': 'butterfly',
                'user': 'postgres',
                'password': '1234'
            }

    @classmethod
    def from_file(cls, path: str):
        if os.path.exists(path):
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return cls(**data)
        return cls()

    @classmethod
    def from_env(cls):
        return cls(
            GITHUB_TOKEN=os.getenv('GITHUB_TOKEN', ''),
            GITHUB_REPO=os.getenv('GITHUB_REPO', 'butterfly/crm'),
            GITHUB_ENABLED=os.getenv('GITHUB_ENABLED', 'true').lower() == 'true',
            EMAIL_ENABLED=os.getenv('EMAIL_ENABLED', 'true').lower() == 'true',
            SMTP_HOST=os.getenv('SMTP_HOST', 'smtp.gmail.com'),
            SMTP_PORT=int(os.getenv('SMTP_PORT', '587')),
            EMAIL_USERNAME=os.getenv('EMAIL_USERNAME', ''),
            EMAIL_PASSWORD=os.getenv('EMAIL_PASSWORD', ''),
            EMAIL_RECIPIENTS=os.getenv('EMAIL_RECIPIENTS', '').split(',') if os.getenv('EMAIL_RECIPIENTS') else [],
            DB_CONFIG={
                'host': os.getenv('DB_HOST', 'localhost'),
                'port': int(os.getenv('DB_PORT', '5432')),
                'dbname': os.getenv('DB_NAME', 'butterfly'),
                'user': os.getenv('DB_USER', 'postgres'),
                'password': os.getenv('DB_PASSWORD', '1234')
            }
        )
