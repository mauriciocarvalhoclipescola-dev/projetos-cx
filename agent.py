"""Agente de primeiro contato para novos projetos do Runrun.it.

Fluxo:
  1. Recebe o ID de um projeto recém-atribuído.
  2. Usa ferramentas para buscar dados do projeto e do cliente no Runrun.it.
  3. Redige e envia um email de primeiro contato personalizado.
"""
import json
import logging
import anthropic
from email_sender import send_email
from runrun_client import RunrunClient

logger = logging.getLogger(__name__)

_runrun = RunrunClient()
_client = anthropic.Anthropic()

SYSTEM_PROMPT = """Você é um especialista em Customer Experience (CX).
Sua tarefa é escrever e enviar mensagens de primeiro contato profissionais e
personalizadas para clientes de novos projetos.

Diretrizes para a mensagem:
- Apresente-se pelo nome (use as informações do usuário responsável)
- Mencione o projeto pelo nome exato
- Demonstre que leu e entendeu o escopo descrito
- Proponha um próximo passo concreto (ex: reunião de alinhamento)
- Mantenha tom profissional, acolhedor e direto
- Escreva inteiramente em português do Brasil
- Formate o corpo do email em HTML limpo

Etapas obrigatórias:
1. Buscar detalhes do projeto
2. Buscar informações de contato do cliente
3. Redigir a mensagem personalizada
4. Enviar o email"""

_TOOLS = [
    {
        "name": "get_project_details",
        "description": (
            "Busca os detalhes completos de um projeto no Runrun.it: "
            "nome, descrição, cliente associado, datas e outras informações relevantes."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "project_id": {
                    "type": "string",
                    "description": "ID numérico do projeto no Runrun.it.",
                }
            },
            "required": ["project_id"],
        },
    },
    {
        "name": "get_client_info",
        "description": (
            "Busca as informações de contato de um cliente no Runrun.it: "
            "nome, email, telefone e outros dados cadastrais."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "client_id": {
                    "type": "string",
                    "description": "ID do cliente no Runrun.it.",
                }
            },
            "required": ["client_id"],
        },
    },
    {
        "name": "send_first_contact_email",
        "description": "Envia o email de primeiro contato para o cliente do projeto.",
        "input_schema": {
            "type": "object",
            "properties": {
                "to_email": {
                    "type": "string",
                    "description": "Endereço de email do destinatário.",
                },
                "to_name": {
                    "type": "string",
                    "description": "Nome completo do destinatário.",
                },
                "subject": {
                    "type": "string",
                    "description": "Assunto do email.",
                },
                "body_html": {
                    "type": "string",
                    "description": "Corpo do email em formato HTML.",
                },
                "body_text": {
                    "type": "string",
                    "description": "Corpo do email em texto puro (fallback para clientes sem HTML).",
                },
            },
            "required": ["to_email", "to_name", "subject", "body_html", "body_text"],
        },
    },
]


def _execute_tool(name: str, tool_input: dict) -> str:
    """Despacha a chamada de ferramenta e retorna o resultado como JSON."""
    if name == "get_project_details":
        try:
            data = _runrun.get_project(tool_input["project_id"])
            return json.dumps(data, ensure_ascii=False, indent=2)
        except Exception as exc:
            logger.error("Erro ao buscar projeto %s: %s", tool_input.get("project_id"), exc)
            return json.dumps({"error": str(exc)})

    if name == "get_client_info":
        try:
            data = _runrun.get_client(tool_input["client_id"])
            return json.dumps(data, ensure_ascii=False, indent=2)
        except Exception as exc:
            logger.error("Erro ao buscar cliente %s: %s", tool_input.get("client_id"), exc)
            return json.dumps({"error": str(exc)})

    if name == "send_first_contact_email":
        try:
            send_email(
                to_email=tool_input["to_email"],
                to_name=tool_input["to_name"],
                subject=tool_input["subject"],
                body_html=tool_input["body_html"],
                body_text=tool_input["body_text"],
            )
            logger.info(
                "Email enviado para %s <%s>",
                tool_input["to_name"],
                tool_input["to_email"],
            )
            return json.dumps({"success": True, "message": "Email enviado com sucesso."})
        except Exception as exc:
            logger.error("Erro ao enviar email: %s", exc)
            return json.dumps({"error": str(exc)})

    return json.dumps({"error": f"Ferramenta '{name}' não reconhecida."})


def run_first_contact_agent(project_id: str) -> str:
    """Executa o agente de primeiro contato para o projeto indicado.

    Retorna a mensagem final do agente após concluir todas as etapas.
    """
    logger.info("[agent] Iniciando para projeto id=%s", project_id)

    messages: list[dict] = [
        {
            "role": "user",
            "content": (
                f"Um novo projeto foi atribuído a mim no Runrun.it.\n"
                f"ID do projeto: {project_id}\n\n"
                "Execute as etapas a seguir:\n"
                "1. Busque os detalhes do projeto.\n"
                "2. Identifique o cliente e busque suas informações de contato.\n"
                "3. Redija uma mensagem de primeiro contato personalizada.\n"
                "4. Envie o email para o cliente.\n\n"
                "Personalize a mensagem com base nas informações reais do projeto e do cliente."
            ),
        }
    ]

    while True:
        response = _client.messages.create(
            model="claude-opus-4-6",
            max_tokens=4096,
            system=SYSTEM_PROMPT,
            tools=_TOOLS,
            messages=messages,
            thinking={"type": "adaptive"},
        )

        # Agent finished — extract final text and return
        if response.stop_reason == "end_turn":
            final_text = next(
                (b.text for b in response.content if b.type == "text"),
                "Agente finalizado.",
            )
            logger.info("[agent] Concluído para projeto id=%s", project_id)
            return final_text

        tool_blocks = [b for b in response.content if b.type == "tool_use"]
        if not tool_blocks:
            # No tool calls and not end_turn — unexpected; bail out
            break

        # Append assistant turn (includes thinking + tool_use blocks)
        messages.append({"role": "assistant", "content": response.content})

        # Execute every requested tool and collect results
        tool_results = [
            {
                "type": "tool_result",
                "tool_use_id": tb.id,
                "content": _execute_tool(tb.name, tb.input),
            }
            for tb in tool_blocks
        ]
        messages.append({"role": "user", "content": tool_results})

    return "Processo concluído."
