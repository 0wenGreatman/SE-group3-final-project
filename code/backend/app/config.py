import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


@dataclass
class Settings:
    database_url: str = os.getenv("DATABASE_URL", "")
    environment: str = os.getenv("APP_ENV", "production")
    dev_tools: bool = os.getenv("DEV_TOOLS", "false").lower() == "true"
    frontend_url: str = os.getenv("FRONTEND_URL", "http://127.0.0.1:5173").rstrip("/")
    allowed_origins: tuple = tuple(os.getenv("ALLOWED_ORIGINS", "http://127.0.0.1:5173").split(","))
    cookie_secure: bool = os.getenv("COOKIE_SECURE", "true").lower() == "true"
    smtp_host: str = os.getenv("SMTP_HOST", "127.0.0.1")
    smtp_port: int = int(os.getenv("SMTP_PORT", "1025"))
    smtp_from: str = os.getenv("SMTP_FROM", "JoinPal <noreply@joinpal.test>")
    smtp_starttls: bool = os.getenv("SMTP_STARTTLS", "true").lower() == "true"
    smtp_username: str = os.getenv("SMTP_USERNAME", "")
    smtp_password: str = os.getenv("SMTP_PASSWORD", "")
    mailpit_url: str = os.getenv("MAILPIT_URL", "http://127.0.0.1:8025")

    def validate(self):
        if not self.database_url.startswith("mysql+pymysql://"):
            raise ValueError("Set DATABASE_URL to a MySQL PyMySQL connection URL")
        if self.environment != "development" and (self.dev_tools or not self.cookie_secure):
            raise ValueError("Production requires DEV_TOOLS=false and COOKIE_SECURE=true")
