import asyncio
import json
import os
import subprocess
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

# Caminhos base do projeto
ROOT_DIR = Path(__file__).resolve().parent.parent
MEMORY_FILE = ROOT_DIR / "memory" / "regras_roblox.md"
DATASET_FILE = ROOT_DIR / "datasets" / "luau_exemplos.jsonl"

# Carrega GEMINI_API_KEY do arquivo .env na raiz do projeto
load_dotenv(ROOT_DIR / ".env")

# Lista segura de aplicativos que o agente pode abrir no Windows
APPS_PERMITIDOS = {
    "bloco_de_notas": "notepad.exe",
    "explorador": "explorer.exe",
    "calculadora": "calc.exe",
    # Descomente e ajuste se quiser abrir Blender ou Studio pelo agente:
    # "blender": r"C:\Program Files\Blender Foundation\Blender 4.2\blender.exe",
}


def carregar_memoria() -> str:
    """Lê as regras e preferências salvas em memory/regras_roblox.md."""
    if MEMORY_FILE.exists():
        return MEMORY_FILE.read_text(encoding="utf-8")
    return ""


def abrir_app(nome_app: str) -> str:
    """Abre um aplicativo permitido no Windows pelo nome.

    Args:
        nome_app: Nome do app (ex: 'bloco_de_notas', 'explorador', 'calculadora').
    """
    chave = nome_app.strip().lower()
    if chave not in APPS_PERMITIDOS:
        opcoes = ", ".join(APPS_PERMITIDOS.keys())
        return f"App '{nome_app}' não está na lista permitida. Opções: {opcoes}"
    try:
        subprocess.Popen(APPS_PERMITIDOS[chave])
        return f"Aplicativo '{chave}' aberto com sucesso."
    except Exception as e:
        return f"Erro ao abrir '{chave}': {e}"


def salvar_aprendizado(categoria: str, regra: str) -> str:
    """Salva uma nova regra ou preferência aprendida no arquivo de memória do projeto.

    Args:
        categoria: Tema da regra (ex: 'Organização', 'Luau', 'Modelagem 3D', 'Animações').
        regra: Descrição clara da regra ou correção que a IA deve lembrar sempre.
    """
    MEMORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    linha = f"\n- **[{categoria.strip()}]** {regra.strip()}\n"
    with MEMORY_FILE.open("a", encoding="utf-8") as f:
        f.write(linha)
    return f"Aprendizado salvo em {MEMORY_FILE.name}: [{categoria}] {regra}"


def salvar_exemplo_dataset(pedido: str, resposta_ideal: str, contexto: str = "") -> str:
    """Salva um par de pedido e resposta ideal no dataset JSONL para futuros treinos (LoRA).

    Args:
        pedido: O que o usuário pediu para a IA fazer.
        resposta_ideal: O código ou solução aprovada pelo usuário.
        contexto: Detalhes opcionais da estrutura do jogo no Roblox Studio.
    """
    DATASET_FILE.parent.mkdir(parents=True, exist_ok=True)
    registro = {
        "instruction": pedido.strip(),
        "input": contexto.strip(),
        "output": resposta_ideal.strip(),
    }
    with DATASET_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(registro, ensure_ascii=False) + "\n")
    return f"Exemplo salvo no dataset ({DATASET_FILE.name}) com sucesso."


async def main():
    if not os.getenv("GEMINI_API_KEY"):
        print("Erro: GEMINI_API_KEY não encontrada.")
        print("Copie '.env.example' para '.env' e cole sua chave gratuita do Google AI Studio.")
        return

    mcp_bat = os.path.expandvars(r"%LOCALAPPDATA%\Roblox\mcp.bat")
    if not Path(mcp_bat).exists():
        print(f"Aviso: não encontrei '{mcp_bat}'.")
        print("Abra o Roblox Studio → Assistant → ... → Manage MCP Servers → ative 'Enable Studio as MCP server'.")
        return

    server_params = StdioServerParameters(
        command="cmd.exe",
        args=["/c", mcp_bat],
    )

    regras_salvas = carregar_memoria()
    system_prompt = (
        "Você é a BloxMind AI, uma assistente especialista em desenvolvimento de jogos no Roblox "
        "(Luau, organização do Studio, modelagem 3D, animações R15 e playtests).\n"
        "Use as ferramentas MCP do Roblox Studio para inspecionar o jogo, criar scripts, gerar modelos/animações e testar.\n"
        "Quando o usuário te corrigir ou ensinar uma preferência nova, use a ferramenta `salvar_aprendizado`.\n"
        "Quando o usuário aprovar um código ou pedir para guardar para treino futuro, use `salvar_exemplo_dataset`.\n\n"
        "=== REGRAS E MEMÓRIA DO PROJETO ===\n"
        f"{regras_salvas}"
    )

    client = genai.Client()

    print("Conectando ao servidor MCP do Roblox Studio...")
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as studio_session:
            await studio_session.initialize()
            lista = await studio_session.list_tools()
            print(f"Conectado! {len(lista.tools)} ferramentas do Roblox Studio disponíveis.")
            print("Digite 'sair' para encerrar.\n")

            chat = client.aio.chats.create(
                model="gemini-3.8-flash",
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    tools=[abrir_app, salvar_aprendizado, salvar_exemplo_dataset, studio_session],
                ),
            )

            while True:
                pedido = await asyncio.to_thread(input, "Você > ")
                if pedido.strip().lower() in {"sair", "exit", "quit"}:
                    break
                if not pedido.strip():
                    continue

                try:
                    resposta = await chat.send_message(pedido)
                    print(f"\nIA > {resposta.text}\n")
                except Exception as e:
                    msg = str(e)
                    if "429" in msg:
                        print("\n[Limite por minuto atingido]: aguarde ~30 segundos e tente novamente.\n")
                    else:
                        print(f"\n[Erro]: {e}\n")


if __name__ == "__main__":
    asyncio.run(main())
