# BloxMind AI — Agente MCP Evolutivo para Roblox Studio

Agente de IA leve em Python conectado via **MCP (Model Context Protocol)** ao **Roblox Studio** (e futuramente ao **Blender**) para programar em Luau, organizar projetos, criar modelos 3D e animações — projetado para rodar bem até em PCs com **7 GB de RAM** usando APIs gratuitas na nuvem.

## Arquitetura

- **Cérebro (Nuvem — 0 MB de RAM local):** API gratuita do Gemini (`gemini-3.8-flash`) via Google AI Studio.
- **Orquestrador (Terminal — ~80 MB de RAM):** `agent/agente_roblox.py` rodando no PowerShell.
- **Mãos (MCP + Ferramentas locais):**
  - Servidor MCP nativo do **Roblox Studio** (scripts Luau, hierarquia, playtest, malhas 3D e animações R15).
  - Memória persistente em `memory/regras_roblox.md` (o agente aprende suas correções e preferências).
  - Coleta de exemplos em `datasets/luau_exemplos.jsonl` para futuros treinos com LoRA no Google Colab.

## Estrutura do Projeto

```text
├── agent/
│   └── agente_roblox.py      # Script principal do agente MCP
├── memory/
│   └── regras_roblox.md      # Regras, organização e preferências aprendidas
├── datasets/
│   └── luau_exemplos.jsonl   # Exemplos salvos para fine-tuning futuro (LoRA)
├── .env.example              # Modelo para colocar sua GEMINI_API_KEY
├── .gitignore                # Protege sua chave .env e arquivos temporários
├── requirements.txt          # Dependências Python
├── LICENSE                   # Licença MIT
└── README.md
```

## Como Rodar (Windows / PowerShell)

1. **Ative o MCP no Roblox Studio:**
   Abra o Roblox Studio → **Assistant** → **…** → **Manage MCP Servers** → ative **Enable Studio as MCP server**.

2. **Crie um ambiente virtual e instale as dependências:**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

3. **Configure sua chave gratuita do Google AI Studio:**
   Copie `.env.example` para `.env` e coloque sua chave em `GEMINI_API_KEY`.

4. **Execute o agente (com o Roblox Studio aberto):**
   ```powershell
   python agent/agente_roblox.py
   ```

## Plano Evolutivo

- [x] **Fase 1:** Estrutura do repositório + agente MCP leve conectado ao Roblox Studio.
- [ ] **Fase 2:** Criar o primeiro joguinho simples (scripts Luau, organização de pastas e objetos 3D básicos).
- [ ] **Fase 3:** Evoluir a memória de regras + montar dataset para fine-tuning com LoRA no Google Colab.
- [ ] **Fase 4:** Expandir modelagem 3D (Studio + Blender MCP) e animações R15.

## Licença

Distribuído sob a licença MIT. Veja o arquivo `LICENSE` para mais detalhes.
