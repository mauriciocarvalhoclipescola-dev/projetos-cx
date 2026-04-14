"""Servidor de webhook FastAPI para eventos do Runrun.it.

Configura um endpoint POST /webhook/runrun que recebe eventos do Runrun.it,
filtra projetos atribuídos ao usuário configurado e dispara o agente de
primeiro contato em background.

Uso:
    uvicorn webhook:app --host 0.0.0.0 --port 8000
"""
import hashlib
import hmac
import json
import logging
from contextlib import asynccontextmanager

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request

from agent import run_first_contact_agent
from config import MY_RUNRUN_USER_ID, PORT, RUNRUN_WEBHOOK_SECRET

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s – %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(application: FastAPI):
    logger.info("Servidor iniciado. Aguardando webhooks do Runrun.it…")
    yield
    logger.info("Servidor encerrado.")


app = FastAPI(
    title="Runrun.it First-Contact Agent",
    description="Recebe webhooks do Runrun.it e envia emails de primeiro contato automaticamente.",
    lifespan=lifespan,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _verify_signature(body: bytes, header_signature: str) -> bool:
    """Verifica a assinatura HMAC-SHA256 enviada pelo Runrun.it.

    Retorna True se a verificação passar ou se RUNRUN_WEBHOOK_SECRET não
    estiver configurado (modo sem verificação, útil em desenvolvimento).
    """
    if not RUNRUN_WEBHOOK_SECRET:
        return True
    expected = hmac.new(
        RUNRUN_WEBHOOK_SECRET.encode("utf-8"),
        body,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, header_signature)


def _extract_project_id_and_responsible(payload: dict) -> tuple[str, str]:
    """Extrai o ID do projeto e o ID do responsável de diferentes formatos de payload."""
    # Runrun.it pode enviar o projeto diretamente ou dentro de 'data'
    project_data: dict = payload.get("project") or payload.get("data") or payload
    project_id = str(project_data.get("id", ""))
    responsible_id = str(
        project_data.get("responsible_id")
        or project_data.get("user_id")
        or ""
    )
    return project_id, responsible_id


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.post("/webhook/runrun", status_code=200)
async def runrun_webhook(request: Request, background_tasks: BackgroundTasks):
    """Recebe e processa eventos do Runrun.it."""
    body = await request.body()

    # Verifica assinatura (quando configurada)
    signature = request.headers.get("X-Runrun-Signature", "")
    if RUNRUN_WEBHOOK_SECRET and not _verify_signature(body, signature):
        logger.warning("Assinatura de webhook inválida — requisição rejeitada.")
        raise HTTPException(status_code=401, detail="Assinatura inválida.")

    try:
        payload: dict = json.loads(body)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Payload JSON inválido.")

    event_type: str = (
        payload.get("event_type")
        or payload.get("event")
        or payload.get("type")
        or ""
    )
    logger.info("Evento recebido: %s", event_type)

    # Eventos que indicam um novo projeto atribuído ao usuário
    project_events = {
        "project.created",
        "project.assigned",
        "project.responsible_changed",
    }

    if event_type in project_events:
        project_id, responsible_id = _extract_project_id_and_responsible(payload)

        if not project_id:
            logger.warning("Evento %s sem project_id — ignorado.", event_type)
            return {"status": "ignored", "reason": "project_id ausente"}

        if responsible_id and responsible_id != MY_RUNRUN_USER_ID:
            logger.info(
                "Projeto %s atribuído a %s (não a mim) — ignorado.",
                project_id,
                responsible_id,
            )
            return {"status": "ignored", "reason": "projeto atribuído a outro usuário"}

        logger.info(
            "Novo projeto %s atribuído a mim. Disparando agente de primeiro contato.",
            project_id,
        )
        background_tasks.add_task(run_first_contact_agent, project_id)
        return {"status": "accepted", "project_id": project_id}

    return {"status": "ignored", "reason": f"evento '{event_type}' não tratado"}


@app.post("/trigger/{project_id}", status_code=202)
async def trigger_manually(project_id: str, background_tasks: BackgroundTasks):
    """Dispara o agente manualmente para um projeto específico (uso em testes)."""
    logger.info("Disparo manual para projeto %s", project_id)
    background_tasks.add_task(run_first_contact_agent, project_id)
    return {"status": "accepted", "project_id": project_id}


@app.get("/health")
async def health():
    """Endpoint de health check."""
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn
    from config import HOST

    uvicorn.run("webhook:app", host=HOST, port=PORT, reload=False)
