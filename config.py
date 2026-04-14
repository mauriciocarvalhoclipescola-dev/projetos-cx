import os
from dotenv import load_dotenv

load_dotenv()


def _require(key: str) -> str:
    value = os.getenv(key)
    if not value:
        raise RuntimeError(f"Variável de ambiente obrigatória não definida: {key}")
    return value


ANTHROPIC_API_KEY: str = _require("ANTHROPIC_API_KEY")

RUNRUN_APP_KEY: str = _require("RUNRUN_APP_KEY")
RUNRUN_USER_TOKEN: str = _require("RUNRUN_USER_TOKEN")
RUNRUN_WEBHOOK_SECRET: str = os.getenv("RUNRUN_WEBHOOK_SECRET", "")
MY_RUNRUN_USER_ID: str = _require("MY_RUNRUN_USER_ID")

SMTP_HOST: str = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER: str = _require("SMTP_USER")
SMTP_PASSWORD: str = _require("SMTP_PASSWORD")
EMAIL_FROM: str = os.getenv("EMAIL_FROM", SMTP_USER)
EMAIL_FROM_NAME: str = os.getenv("EMAIL_FROM_NAME", "")

HOST: str = os.getenv("HOST", "0.0.0.0")
PORT: int = int(os.getenv("PORT", "8000"))
