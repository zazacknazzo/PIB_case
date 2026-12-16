# Ópria — demonstração PIB

Gestão inteligente de vendas e finanças para PMEs de serviços, com simulação de capacidade de crédito. O projeto anterior continua intacto. Esta versão usa uma interface web mobile-first sem build npm, FastAPI, SQLite separado, WebSocket e o transporte WAHA existente.

## Rodar

Na branch feat/opria-demo, a partir da raiz (Python 3.12+, Docker para WhatsApp):
- Pare qualquer instância anterior da PIB na porta 8791.
- Chat de teste: sh run-opria.sh --web
- WhatsApp: sh run-opria.sh
- Abra http://127.0.0.1:8791/. O banco runtime/opria.sqlite3 tem histórico fictício identificado.
- Configure o .env exclusivo da PIB conforme README.md e faça pareamento privado em /parear. Não projete o QR de pareamento. Use somente participantes autorizados. Não exponha à rede. A sessão da PIB anterior pode ser usada se verificada, nunca execute dois servidores juntos.
- O chat web não exige credenciais externas. Não é um fallback silencioso de WhatsApp: aparece identificado.

## Roteiro
1. Início: mostre dinheiro e resultado, com dados fictícios de três meses.
2. No chat de teste ou WhatsApp, envie "Limpeza de pele amanhã às 14h por 150". A proposta exige CONFIRMO.
3. Em Agenda, edite o custo da limpeza de pele de R$45 para R$90. Margem mínima 25% e comissão/taxas 25%: o piso passa a R$180. Confirme a proposta anterior: ela será recusada.
4. Envie "Limpeza de pele amanhã às 14h por 180", depois "CONFIRMO". Mostre o agendamento em Agenda. Um segundo cliente não pode reservar o mesmo horário do mesmo profissional.
5. Clique Simular pagamento e Marcar realizado (simulação explícita da realização). Dinheiro e resultado se atualizam separadamente.
6. Abra Crédito: estimativa explicável a partir dos últimos três meses completos, cenário de estresse e cobertura hipotética de 1,5x. Ajuste prazo, juros e parcelas existentes. A agenda futura é informação complementar, não aprovação.
7. Use Dinheiro para registrar uma despesa e sua baixa; não há transferência de dinheiro.

## Integrações e limites
- WAHA: adaptador original, allowlist, conta verificada e deduplicação. Pareamento e conversa real precisam ser verificados no aparelho nesta versão.
- Atendimento por regras de intenção e proposta explícita. Com PIB_OPENAI_KEY exclusiva, a classificação de serviços usa OpenAI opcionalmente para mensagens sem identificação explícita, com fallback local. Não enviar dados sensíveis ou reais de pacientes. A classificação não autoriza valores, horários ou confirmação. O motor de margem usa centavos e valores controlados. Não há integração real com agenda externa ou ERP. O domínio local é a base para adaptadores futuros.
- Asaas opcional: configure PIB_ASAAS_KEY e PIB_ASAAS_CUSTOMER exclusivos de sandbox. A ação Criar Pix de teste cria cobrança no sandbox; marque como paga no sandbox e use Conciliar. Só RECEIVED confirma baixa; não há webhook nem envio automático do QR. Não há acesso a produção. Operações incertas exigem conferência, sem reenvio automático.
- Despesas e baixa são registros locais, não pagamentos bancários. Custos variáveis são reconhecidos no resultado do serviço e geram uma despesa a pagar automaticamente. A baixa é explícita; não há transferência bancária nem dupla contagem na DRE. Movimentação de caixa não é saldo bancário.
- Todos os dados sem integração são fictícios; não usar dados de pacientes. O simulador não é score validado, oferta ou concessão. Não há funding, parceiro contratado ou pagamento real. Oportunidade de embedded lending depende de instituição autorizada e validação.
- O modelo de agenda é deliberadamente limitado: profissionais e catálogo iniciais, um serviço por proposta, blocos de 30 minutos, expediente 9–18h. Não há múltiplas unidades, feriados ou cancelamento via cliente de agendamento confirmado.
- Para reiniciar a demo, pare o servidor e mova runtime/opria.sqlite3 para uma cópia de backup; não apague o banco anterior.

## Testes
.venv/bin/python -m pytest -q
node --check opria/app.js
O workflow de CI executa a suíte no GitHub. Não confundir testes simulados com prova de integração em produção.
