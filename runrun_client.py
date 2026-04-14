"""Cliente para a API REST do Runrun.it."""
import logging
import httpx
from config import RUNRUN_APP_KEY, RUNRUN_USER_TOKEN

logger = logging.getLogger(__name__)

BASE_URL = "https://runrun.it/api/v1.0"
_TIMEOUT = 30


class RunrunClient:
    """Wrapper sobre a API v1.0 do Runrun.it."""

    def __init__(self) -> None:
        self._headers = {
            "App-Key": RUNRUN_APP_KEY,
            "User-Token": RUNRUN_USER_TOKEN,
            "Content-Type": "application/json",
        }

    def _get(self, path: str) -> dict:
        url = f"{BASE_URL}{path}"
        with httpx.Client(timeout=_TIMEOUT) as http:
            resp = http.get(url, headers=self._headers)
            resp.raise_for_status()
            return resp.json()

    def get_project(self, project_id: str) -> dict:
        """Retorna os dados de um projeto pelo ID."""
        logger.debug("Buscando projeto %s", project_id)
        return self._get(f"/projects/{project_id}")

    def get_client(self, client_id: str) -> dict:
        """Retorna os dados de um cliente pelo ID."""
        logger.debug("Buscando cliente %s", client_id)
        return self._get(f"/clients/{client_id}")

    def get_user(self, user_id: str) -> dict:
        """Retorna os dados de um usuário pelo ID."""
        logger.debug("Buscando usuário %s", user_id)
        return self._get(f"/users/{user_id}")
