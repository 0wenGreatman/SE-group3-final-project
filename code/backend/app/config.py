import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


@dataclass
class Settings:
    client_ip_source: str = os.getenv("CLIENT_IP_SOURCE", "direct")
    database_url: str = field(default=os.getenv("DATABASE_URL", ""), repr=False)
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
    smtp_password: str = field(default=os.getenv("SMTP_PASSWORD", ""), repr=False)
    mail_transport: str = os.getenv("MAIL_TRANSPORT", "smtp")
    gmail_sender: str = os.getenv("GMAIL_SENDER", "")
    gmail_credentials_file: str = os.getenv("GMAIL_CREDENTIALS_FILE", "")
    gmail_client_id: str = field(default=os.getenv("GMAIL_CLIENT_ID", ""), repr=False)
    gmail_client_secret: str = field(default=os.getenv("GMAIL_CLIENT_SECRET", ""), repr=False)
    gmail_refresh_token: str = field(default=os.getenv("GMAIL_REFRESH_TOKEN", ""), repr=False)
    mailpit_url: str = os.getenv("MAILPIT_URL", "http://127.0.0.1:8025")

    def validate(self):
        if self.client_ip_source not in {"direct", "railway", "cloud-run"}:
            raise ValueError("CLIENT_IP_SOURCE must be direct, railway or cloud-run")
        if self.mail_transport not in {"smtp", "gmail"}:
            raise ValueError("MAIL_TRANSPORT must be smtp or gmail")
        if self.mail_transport == "gmail":
            if self.gmail_credentials_file:
                path = Path(self.gmail_credentials_file)
                if not path.is_absolute():
                    path = ROOT / path
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                    for key in ("client_id", "client_secret", "refresh_token"):
                        value = data[key]
                        if not isinstance(value, str) or not value.strip():
                            raise ValueError()
                        setattr(self, "gmail_" + key, value)
                except (OSError, ValueError, KeyError, TypeError):
                    raise ValueError("Cannot load Gmail credential file") from None
            if not all((self.gmail_client_id, self.gmail_client_secret, self.gmail_refresh_token, self.gmail_sender)):
                raise ValueError("Gmail requires sender, client ID, client secret and refresh token")
            from email_validator import validate_email, EmailNotValidError
            try:
                self.gmail_sender = validate_email(self.gmail_sender, check_deliverability=False).normalized
            except EmailNotValidError:
                raise ValueError("GMAIL_SENDER must be a valid email address") from None
        if not self.database_url.startswith("mysql+pymysql://"):
            raise ValueError("Set DATABASE_URL to a MySQL PyMySQL connection URL")
        if self.environment != "development" and (self.dev_tools or not self.cookie_secure):
            raise ValueError("Production requires DEV_TOOLS=false and COOKIE_SECURE=true")
