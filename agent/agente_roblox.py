import asyncio
import json
import os
import subprocess
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from google import genai
from google.genai import types
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

# Caminhos base do projeto
ROOT_DIR = Path(__file__).resolve().parent.parent
MEMORY_FILE = ROOT_DIR / "memory" / "regras_roblox.md"
DATASET_FILE = ROOT_DIR / "datasets" / "luau_exemplos.jsonl"

# Carrega variáveis do arquivo .env na raiz do projeto
load_dotenv(ROOT_DIR / ".env")

# Modelo padrão (você pode trocar para "gemini-3.5-flash-lite" no .env se quiser mais RPM)
MODELO = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

# Lista segura de aplicativos que o agente pode abrir no Windows
APPS_PERMITIDOS = {
    "bloco_de_notas": "notepad.exe",
    "explorador": "explorer.exe",
    "calculadora": "calc.exe",
    # Descomente e ajuste se quiser abrir o Blender pelo agente:
    # "blender": r"C:\Program Files\Blender Foundation\Blender 4.2\blender.exe",
}


def carregar_memoria() -> str:
    """Lê as regras e preferências salvas em memory/regras_roblox.md."""
    if MEMORY_FILE.exists():
        return MEMORY_FILE.read_text(encoding="utf-8")
    return ""


def abrir_app(nome_app: str) -> str:
    """Abre um aplicativo permitido no Windows pelo nome."""
    chave = str(nome_app).strip().lower()
    if chave not in APPS_PERMITIDOS:
        opcoes = ", ".join(APPS_PERMITIDOS.keys())
        return f"App '{nome_app}' não está na lista permitida. Opções: {opcoes}"
    try:
        subprocess.Popen(APPS_PERMITIDOS[chave])
        return f"Aplicativo '{chave}' aberto com sucesso."
    except Exception as e:
        return f"Erro ao abrir '{chave}': {e}"


def salvar_aprendizado(categoria: str, regra: str) -> str:
    """Salva uma nova regra ou preferência aprendida em memory/regras_roblox.md."""
    MEMORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    linha = f"\n- **[{str(categoria).strip()}]** {str(regra).strip()}\n"
    with MEMORY_FILE.open("a", encoding="utf-8") as f:
        f.write(linha)
    return f"Aprendizado salvo em {MEMORY_FILE.name}: [{categoria}] {regra}"


def salvar_exemplo_dataset(pedido: str, resposta_ideal: str, contexto: str = "") -> str:
    """Salva um par de pedido e solução aprovada no dataset JSONL para treino LoRA."""
    DATASET_FILE.parent.mkdir(parents=True, exist_ok=True)
    registro = {
        "instruction": str(pedido).strip(),
        "input": str(contexto).strip(),
        "output": str(resposta_ideal).strip(),
    }
    with DATASET_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(registro, ensure_ascii=False) + "\n")
    return f"Exemplo salvo no dataset ({DATASET_FILE.name}) com sucesso."


FERRAMENTAS_LOCAIS = {
    "abrir_app": abrir_app,
    "salvar_aprendizado": salvar_aprendizado,
    "salvar_exemplo_dataset": salvar_exemplo_dataset,
}


def limpar_schema(obj: Any) -> Any:
    """Remove campos booleanos (como additionalProperties: false) que quebram o SDK do Gemini."""
    if isinstance(obj, dict):
        limpo = {}
        for k, v in obj.items():
            if k == "$schema":
                continue
            if k in ("additionalProperties", "items") and isinstance(v, bool):
                continue
            limpo[k] = limpar_schema(v)
        return limpo
    if isinstance(obj, list):
        return [limpar_schema(item) for item in obj]
    return obj


def montar_declaracoes_locais() -> list[types.FunctionDeclaration]:
    """Declara as ferramentas Python locais no formato do Gemini."""
    return [
        types.FunctionDeclaration(
            name="abrir_app",
            description="Abre um aplicativo permitido no Windows (ex: bloco_de_notas, explorador, calculadora).",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "nome_app": {"type": "string", "description": "Nome do app permitido."}
                },
                "required": ["nome_app"],
            },
        ),
        types.FunctionDeclaration(
            name="salvar_aprendizado",
            description="Salva uma nova regra, correção ou preferência do usuário em memory/regras_roblox.md.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "categoria": {
                        "type": "string",
                        "description": "Tema da regra (Organização, Luau, Modelagem 3D, Animações).",
                    },
                    "regra": {
                        "type": "string",
                        "description": "Descrição clara da regra que a IA deve sempre seguir.",
                    },
                },
                "required": ["categoria", "regra"],
            },
        ),
        types.FunctionDeclaration(
            name="salvar_exemplo_dataset",
            description="Salva um par de pedido e código/solução aprovada no dataset JSONL para treino LoRA.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "pedido": {"type": "string", "description": "O que o usuário pediu."},
                    "resposta_ideal": {"type": "string", "description": "Código ou solução aprovada."},
                    "contexto": {"type": "string", "description": "Detalhes opcionais do projeto."},
                },
                "required": ["pedido", "resposta_ideal"],
            },
        ),
    ]


def montar_declaracoes_mcp(mcp_tools: list[Any]) -> list[types.FunctionDeclaration]:
    """Converte ferramentas do servidor MCP para FunctionDeclaration com schema limpo."""
    declaracoes = []
    for tool in mcp_tools:
        schema_attr = getattr(tool, "input_schema", None) or getattr(tool, "inputSchema", None)
        raw_schema = schema_attr if isinstance(schema_attr, dict) else {}
        schema_limpo = limpar_schema(raw_schema)
        if not schema_limpo:
            schema_limpo = {"type": "object", "properties": {}}
        if "type" not in schema_limpo:
            schema_limpo["type"] = "object"
        declaracoes.append(
            types.FunctionDeclaration(
                name=tool.name,
                description=tool.description or f"Ferramenta MCP {tool.name}",
                parameters_json_schema=schema_limpo,
            )
        )
    return declaracoes


def formatar_resultado_mcp(result: Any) -> str:
    """Extrai texto legível da resposta retornada por uma ferramenta MCP."""
    partes = []
    for item in getattr(result, "content", []) or []:
        if hasattr(item, "text") and item.text is not None:
            partes.append(str(item.text))
        else:
            partes.append(str(item))
    texto = "\n".join(partes).strip()
    if getattr(result, "is_error", False) or getattr(result, "isError", False):
        return f"Erro da ferramenta MCP: {texto or 'erro desconhecido'}"
    return texto or "Executado com sucesso."


async def enviar_com_retry(chat: Any, conteudo: Any) -> Any:
    """Envia mensagem ao Gemini com espera automática caso bata o limite por minuto (429)."""
    for tentativa in range(3):
        try:
            return await chat.send_message(conteudo)
        except Exception as e:
            if "429" in str(e) and tentativa < 2:
                espera = 20 * (tentativa + 1)
                print(f"  [Limite por minuto] Aguardando {espera}s para continuar automaticamente...")
                await asyncio.sleep(espera)
            else:
                raise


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

    server_params = StdioServerParameters(command="cmd.exe", args=["/c", mcp_bat])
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

    print(f"Conectando ao servidor MCP do Roblox Studio (modelo: {MODELO})...")
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as studio_session:
            await studio_session.initialize()
            lista = await studio_session.list_tools()

            declaracoes = montar_declaracoes_locais() + montar_declaracoes_mcp(lista.tools)
            ferramentas_tool = types.Tool(function_declarations=declaracoes)

            print(f"Conectado! {len(lista.tools)} ferramentas do Roblox Studio disponíveis.")
            print("Digite 'sair' para encerrar.\n")

            chat = client.aio.chats.create(
                model=MODELO,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    tools=[ferramentas_tool],
                ),
            )

            while True:
                pedido = await asyncio.to_thread(input, "Você > ")
                if pedido.strip().lower() in {"sair", "exit", "quit"}:
                    break
                if not pedido.strip():
                    continue

                try:
                    resposta = await enviar_com_retry(chat, pedido)

                    # Loop de execução das ferramentas chamadas pela IA
                    while resposta.function_calls:
                        partes_resposta = []
                        for fc in resposta.function_calls:
                            nome = fc.name
                            args = dict(fc.args or {})
                            resumo_args = json.dumps(args, ensure_ascii=False)
                            if len(resumo_args) > 120:
                                resumo_args = resumo_args[:120] + "..."
                            print(f"  [Ferramenta] {nome}({resumo_args})")

                            if nome in FERRAMENTAS_LOCAIS:
                                try:
                                    saida = FERRAMENTAS_LOCAIS[nome](**args)
                                except Exception as err:
                                    saida = f"Erro ao executar {nome}: {err}"
                            else:
                                try:
                                    res_mcp = await studio_session.call_tool(nome, args)
                                    saida = formatar_resultado_mcp(res_mcp)
                                except Exception as err:
                                    saida = f"Erro ao chamar ferramenta MCP {nome}: {err}"

                            partes_resposta.append(
                                types.Part.from_function_response(
                                    name=nome,
                                    response={"result": saida},
                                )
                            )

                        resposta = await enviar_com_retry(chat, partes_resposta)

                    if resposta.text:
                        print(f"\nIA > {resposta.text}\n")
                    else:
                        print("\nIA > (Ação concluída sem texto adicional.)\n")

                except Exception as e:
                    print(f"\n[Erro]: {e}\n")


if __name__ == "__main__":
    asyncio.run(main())