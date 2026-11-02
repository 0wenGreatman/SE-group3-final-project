"""Pin transport before importing app.main, which creates the default app."""
import os

os.environ.update({
    "MAIL_TRANSPORT": "smtp", "SMTP_HOST": "127.0.0.1", "SMTP_PORT": "1025",
    "SMTP_STARTTLS": "false", "SMTP_USERNAME": "", "SMTP_PASSWORD": "",
    "SMTP_FROM": "JoinPal <noreply@joinpal.test>", "GMAIL_CREDENTIALS_FILE": "",
    "GMAIL_CLIENT_ID": "", "GMAIL_CLIENT_SECRET": "", "GMAIL_REFRESH_TOKEN": "",
})
