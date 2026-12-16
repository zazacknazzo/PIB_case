# Ópria — instruções para agentes de desenvolvimento

A direção oficial do produto é [docs/OPRIA.md](docs/OPRIA.md). A ordem de execução para o Codex está em [docs/CODEX-HANDOFF.md](docs/CODEX-HANDOFF.md). Ambos substituem o direcionamento comercial de eletrônicos do README histórico, mas não invalidam o código e os testes existentes.

- Antes de escrever, inspecione o repositório, o estado local e as credenciais exclusivas do PIB sem revelar seus valores. Preserve alterações do usuário.
- Implemente incrementalmente na branch de trabalho escolhida pelo responsável; não faça merge ou sobrescreva a main sem autorização.
- Priorize demo ponta a ponta, simplicidade visual e integridade financeira. Não reinicie o projeto sem justificativa.
- Separe fatos testados, mocks, sandbox e produção. Nenhuma integração pode ser declarada validada apenas porque está configurada.
- Não reutilize bancos, dados pessoais, números comerciais, sessões ou segredos da Lívia ou do HELLIUS. Reaproveite somente código autorizado.
- Não movimente dinheiro real, conceda crédito ou utilize dados médicos. Utilize participantes autorizados e dados fictícios de demonstração.
- Execute testes existentes e novos, build e teste no navegador; registre o commit, evidências e bloqueios. Nunca inclua segredos no Git.

## Sprint atual — crédito prospectivo

Na branch `codex/opria-credito`, leia [docs/CREDIT-INTELLIGENCE.md](docs/CREDIT-INTELLIGENCE.md) antes de alterar o crédito. Ela é a ordem incremental vigente e substitui o Gate 4 antigo nesta sprint. Preserve a implementação publicada no PR #2; não recomece da main histórica. Não implemente outras frentes sem autorização.
