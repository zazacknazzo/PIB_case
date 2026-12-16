# Ópria — instruções para agentes de desenvolvimento

A direção oficial do produto é [docs/OPRIA.md](docs/OPRIA.md). A ordem de execução para o Codex está em [docs/CODEX-HANDOFF.md](docs/CODEX-HANDOFF.md). Ambos substituem o direcionamento comercial de eletrônicos do README histórico, mas não invalidam o código e os testes existentes.

- Antes de escrever, inspecione o repositório, o estado local e as credenciais exclusivas do PIB sem revelar seus valores. Preserve alterações do usuário.
- Implemente incrementalmente na branch de trabalho escolhida pelo responsável; não faça merge ou sobrescreva a main sem autorização.
- Priorize demo ponta a ponta, simplicidade visual e integridade financeira. Não reinicie o projeto sem justificativa.
- Separe fatos testados, mocks, sandbox e produção. Nenhuma integração pode ser declarada validada apenas porque está configurada.
- Não reutilize bancos, dados pessoais, números comerciais, sessões ou segredos da Lívia ou do HELLIUS. Reaproveite somente código autorizado.
- Não movimente dinheiro real, conceda crédito ou utilize dados médicos. Utilize participantes autorizados e dados fictícios de demonstração.
- Execute testes existentes e novos, build e teste no navegador; registre o commit, evidências e bloqueios. Nunca inclua segredos no Git.
