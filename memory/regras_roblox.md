# Memória e Regras do Projeto Roblox

Este arquivo é lido automaticamente pelo agente ao iniciar. Sempre que você corrigir o agente ou definir uma preferência, ela pode ser salva aqui.

## Organização do Roblox Studio
- Coloque `RemoteEvent` e `RemoteFunction` dentro de `ReplicatedStorage/Remotes`.
- Coloque `ModuleScript` compartilhados dentro de `ReplicatedStorage/Modules`.
- Coloque scripts de servidor em `ServerScriptService` e scripts locais em `StarterPlayer/StarterPlayerScripts` (ou `StarterGui` quando forem de interface).
- Use nomes claros e consistentes para pastas, scripts e modelos.

## Padrões de Código Luau
- Sempre valide ações importantes no servidor (nunca confie cegamente no cliente).
- Evite loops infinitos sem `task.wait()`.
- Escreva código limpo, modular e com comentários curtos explicando a lógica principal.

## Modelagem 3D e Animações
- Mantenha peças ancoradas (`Anchored = true`) para cenário e verifique colisões (`CanCollide`) antes de testar.
- Agrupe peças relacionadas dentro de um `Model` com `PrimaryPart` definida.
