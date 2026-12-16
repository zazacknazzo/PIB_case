# Evidências do ensaio de 16/12/2026

Checkout independente em `codex/opria-ensaio-1712`, criado sobre `main` em `f4dde15`. A implementação foi testada em `ecf43dd`. Não foi usada a branch retirada. Os módulos de transporte da Lívia e do HELLIUS foram consultados em leitura para comparar controle de conta e envio. A execução usa a infraestrutura exclusiva do PIB. Banco e aplicação de eletrônicos seguem separados.

## WhatsApp real

A sessão NOWEB existente estava em falha. Após reiniciar a sessão, a conta exclusiva foi verificada, sem novo QR. Os três contatos autorizados foram encontrados. Uma conversa recebida pelo webhook do PIB teve quatro respostas marcadas como lidas pelo transporte, entre 13h25 e 13h27 de Brasília. O atendimento apresentou o catálogo, respondeu sobre massagem, propôs a limpeza e confirmou A34 para 17/12 às 14h. A confirmação precedeu a edição do custo. O valor acordado foi R$ 150. A persistência foi conferida depois do reinício da aplicação.

O aparelho não foi inspecionado visualmente. Os recibos foram conciliados pelo NOWEB. As quatro respostas usaram regras. A execução real do classificador Apple foi verificada separadamente por FastAPI com uma base temporária. Não havia credenciais de OpenAI, Asaas, Omie ou Google Calendar. Esses contratos foram exercitados com HTTP simulado.

| A34 no painel | Movimentação | Resultado | A receber | A pagar |
|---|---:|---:|---:|---:|
| Reserva | R$ 1.461,00 | R$ 1.393,50 | R$ 855,00 | R$ 287,50 |
| Adiantamento simulado | R$ 1.611,00 | R$ 1.393,50 | R$ 705,00 | R$ 287,50 |
| Realização simulada | R$ 1.611,00 | R$ 1.461,00 | R$ 705,00 | R$ 370,00 |

O custo da A34 foi R$ 45 de insumos e R$ 37,50 de comissão. A contribuição foi R$ 67,50. Os registros econômicos são fictícios, sem envio de dinheiro.

## Ensaio web independente

Com base temporária e dois contextos Chrome (1440 × 960 e 390 × 844 emulado), a mudança de R$ 45 para R$ 90 elevou o piso de R$ 90 para R$ 180. A confirmação de R$ 150 foi recusada. Após renegociação, a reserva de R$ 180 aumentou somente o valor a receber. A baixa simulada somou R$ 180 ao caixa e a realização acrescentou R$ 45 ao resultado e R$ 135 às contas a pagar. O registro e a baixa de uma despesa de R$ 50 também passaram. A conexão ao vivo foi interrompida e restabelecida sem recarregar a página. Nenhum erro JavaScript observado.

O simulador de seis meses usou taxa hipotética de 2% ao mês, 24 parcelas, dívida mensal de R$ 500, cobertura de 1,5 e queda de 10% nas entradas. Estimativa sob estresse de R$ 26.269,17 com parcela adicional de R$ 1.388,88. Não há instituição parceira ou concessão.

## Comandos verificados

- `.venv/bin/python -m pytest -q` passou nos 14 testes anteriores e 34 novos, incluindo concorrência, duplicação, expiração, cancelamento, estorno, referências, pagamento divergente e crédito.
- `npm run build` em web passou na verificação TypeScript e no Vite.
- `node e2e.mjs` em web passou contra o servidor temporário. As imagens desse ensaio mostram WhatsApp desativado intencionalmente.
- `./run.sh` reutilizou o Docker do PIB e iniciou o painel em loopback. O reset foi verificado em banco temporário e recusou uma tentativa com porta ocupada.

## Atualização posterior ao ensaio inicial · GPT-6 Luna

A chave exclusiva do PIB foi configurada após o ensaio com regras. A API retornou `gpt-6-luna` e status `completed`. A suíte chegou a 70 testes aprovados, com verificação de histórico isolado, respostas divergentes, escolha das opções, autorização, mudança de custo e disputa de horário durante a geração. Build e ensaio Chrome sem provedor foram repetidos com sucesso.

Em uma base temporária no Chrome, o Luna sugeriu uma massagem e dois horários, entendeu “o segundo”, manteve 14h30 e apresentou a redução de R$ 220 para R$ 209 que o motor permitiu. A autorização explícita criou uma reserva com pagamento pendente. O modelo redigiu as três respostas anteriores à confirmação. O recibo final foi produzido pelo sistema.

Na conta real autorizada, o primeiro atendimento com Luna gerou uma resposta de catálogo para um pedido de relaxamento. Foi registrado aceite no WAHA e confirmação do servidor. Isso não comprova leitura no aparelho. Depois do ajuste para recomendar um único serviço, a repetição do pedido em transporte simulado com a API real ofereceu dois horários de massagem, interpretou o segundo e confirmou mediante autorização. A reserva de teste ficou na base temporária.
