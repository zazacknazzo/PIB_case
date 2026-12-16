# Ordem de implementação — Codex | Ópria

Esta é a ordem de trabalho, não um relatório de execução. Leia AGENTS.md e docs/OPRIA.md integralmente. O objetivo é obter uma demo real e confiável para a banca de 17/12/2026, depois refiná-la. Não encerrar apenas com plano.

## Baseline e reaproveitamento

Repositório: https://github.com/zazacknazzo/PIB_case. O código original de referência é o commit 24a1def1c0b0d04730327931d858f4e0c754e9fd. A main contém esse MVP e documentos de especificação. Inspecione o checkout e alterações locais antes de escrever. Não use commits da implementação retirada do PR #1.

- app/sales.py: motor determinístico de preço/margem, SQLite, confirmações e idempotência. Adaptar de estoque de eletrônicos para serviços/agenda, sem perder guardrails.
- app/main.py: FastAPI, webhooks, WebSocket, controle local e orquestração. Preservar segurança e deduplicação.
- app/waha.py, compose.yaml, pair.html, init.py, reconcile.py e run.sh: infraestrutura de WhatsApp, configuração e pareamento. O README registra troca de mensagens real na versão anterior, mas fechamento completo pelo aparelho ainda pendente após correção NOWEB.
- app/brain.py e local.swift: classificação existente, OpenAI opcional e contingência por regras; adaptar ao domínio de serviços. Não confundir regras com IA real.
- app/external.py: adaptadores Omie (produtos/pedidos, não serviços) e Asaas Sandbox, testados com HTTP simulado. Adaptar contratos antes de usar.
- web/src: React/TypeScript, WebSocket e interface existente. Manter stack preferencial, refatorar para visual Ópria. SQLite continua suficiente.
- tests/: preservar testes históricos ou documentar substituição equivalente de comportamento; acrescentar testes do novo domínio.

Referências autorizadas de infraestrutura (somente leitura, não modificar): Lívia https://github.com/zazacknazzo/rj-studio-ai/tree/codex/livia-continuity-20261209 e HELLIUS https://github.com/zazacknazzo/newhack-foton-/tree/codex/hellius-central-user. Inspecionar apenas módulos úteis. Não copiar sessões, bases, credenciais, dados ou configurações privadas. O PIB já tem WAHA; não reconstruir sem necessidade.

## Execução em gates

**Gate 0 — baseline operacional.** Verificar git status, dependências, testes e build atuais. Confirmar número e participantes autorizados, Docker/WAHA e arquivo .env exclusivo sem imprimir chaves. Registrar disponibilidade de OpenAI, Asaas Sandbox, Omie de teste e agenda externa; não buscar segredos em outros projetos. Se houver credencial ausente, continuar com contingência identificada. Criar branch de implementação independente a partir da main atual.

**Gate 1 — serviços e WhatsApp.** Implementar serviços, profissionais, duração, custos, comissões e agenda, propostas com validade e confirmação explícita. Revalidar preço e disponibilidade atomicamente. Adaptar agente para conversa natural e consultas reais ao backend. Testar chat web e WhatsApp real: primeira mensagem, resposta, negociação, confirmação, recibo NOWEB e reserva persistida, com dois celulares autorizados. Corrigir problemas de transporte sem flexibilizar controles de segurança. Garantir que um cliente não possa acessar dados internos.

**Gate 2 — financeiro.** Modelar eventos financeiros com referência da operação e timestamps: contas a receber, adiantamentos, receita realizada, custos, despesas e respectivas baixas. Atualizar os indicadores ao vivo. Implementar resultado gerencial e contribuição por serviço, movimentação/saldo quando houver base, despesas e recebimentos. Usar centavos, regras determinísticas, snapshot de custos e idempotência. Simular pagamento somente com estado claramente marcado. A realização do serviço precisa ser evento separado.

**Gate 3 — experiência Ópria.** Construir as quatro páginas descritas na especificação, com mobile-first, fundo claro, identidade verde, tipografia legível e linguagem acessível. Nenhum gráfico sem propósito, nenhuma tabela técnica na home. Configurações e pareamento discretos. Usar dados fictícios coerentes que permitam demonstrar variações reais nos indicadores. Testar desktop para projeção e celular. A plataforma precisa funcionar sem credenciais opcionais.

**Gate 4 — crédito.** Implementar simulador explicável de capacidade de pagamento, usando histórico fictício de meses completos, dívidas existentes e cenário de estresse. Calcular no backend ou módulo determinístico compartilhado, com testes de taxa zero, caixa insuficiente e dívida preexistente. Mostrar hipóteses e diferença entre simulação, oferta e concessão. Não incorporar dados de pacientes. Sem score inventado, sem pagamento ou crédito real.

**Gate 5 — integrações.** Asaas Sandbox: gerar cobrança Pix de teste e obter dados do checkout quando a API permitir; validar baixa por consulta ou webhook autenticado; impedir duplicatas. Não operar produção. Omie: verificar API de serviços e empresa exclusivamente de teste, não reutilizar payload de produto como se fosse serviço. Agenda externa: selecionar uma única plataforma (Trinks/Google Calendar/alternativa autorizada) de acordo com acesso, implementar adaptador e testar disponibilidade/criação, sem duas agendas divergentes como fontes de verdade. Se não houver credenciais, deixar integração opcional claramente identificada e não bloquear demo local. Não inventar evidência.

**Gate 6 — aceitação e ensaio.** Rodar testes históricos e novos, build, teste real no navegador desktop/mobile, ensaio ponta a ponta com WhatsApp e contingência web. Verificar reconexão WebSocket, revalidação após aumento de custo, conflito de horário, duplicidade, falha de pagamento, separação caixa/resultado, cancelamento e crédito simulado. Preparar procedimento de reset não destrutivo de dados fictícios e roteiro de 90–120 segundos. Não ampliar escopo se o fluxo central ainda estiver quebrado.

## Critérios de entrega

- Uma pessoa interage pelo WhatsApp real e outra acompanha a Ópria no navegador.
- A conversa cria proposta, confirmação cria reserva sem conflito, pagamento e realização alteram os indicadores corretos.
- Alterar custo invalida proposta antiga quando a margem não se sustenta; nenhuma baixa duplicada.
- Resultado, caixa e contas pendentes conciliam com os eventos de exemplo.
- Simulação de crédito transparente, com parâmetros e base demonstrativa explícitos.
- Interface simples, sem jargão, funcionando em desktop e celular.
- Documentar instalação, execução, pareamento, dados de demo, integração e fallback. Entregar commit/branch, resultados de testes, capturas ou evidências e status real de cada serviço.
- Não declarar "WhatsApp validado" sem confirmação pelo aparelho; "OpenAI validado" sem chamada real autorizada; "ERP/agenda integrados" sem operação verificada; "Pix pago" sem confirmação do provedor. Mock e sandbox devem estar identificados.
- Não publicar segredos; usar .env excluído do Git. Não expor o painel local à internet ou LAN. Não fazer merge na main sem autorização. Preserve a versão anterior e evite migração destrutiva.

Prioridade final: demo funcional completa e clara > integrações opcionais > refinamento visual avançado. O Codex deve executar e testar, não apenas criar documentos.
