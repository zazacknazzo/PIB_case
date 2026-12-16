# Crédito para crescer · orla-1.0

Simulação local da Clínica Orla, com dados demonstrativos. A finalidade é estimar a capacidade adicional de pagamento e explicar como a operação afeta essa estimativa. Não há decisão, oferta, aprovação, CET, movimentação real ou parceiro contratado. Os R$ 100 mil do case permanecem destinados ao negócio.

## Execução e evidências

Use Python 3.12+, Node 22.12+ e Chrome. Na raiz do checkout, sem chaves e sem abrir um banco de produção, execute

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
(cd web && npm ci && npm run build)
.venv/bin/python -m pytest -q -s
.venv/bin/python -m tests.browser_server
```

Abra http://127.0.0.1:8792 para exploração manual. Para um ensaio automatizado use um servidor recém-iniciado e rode `(cd web && node e2e.mjs)` em outro terminal. As capturas e o arquivo `runtime/browser/financeiro.json` ficam fora do Git. Para o ensaio de transferência, inicie `.venv/bin/python -m tests.desk` e rode `(cd web && node desk.mjs)` em outro terminal. Os servidores usam bancos temporários independentes. Ctrl+C encerra cada um.

Em 16/12/2026, a base bd67928 passou em 75 testes. A versão da sprint passou em 94, incluindo os testes existentes de Luna, WAHA, transferência, operação e integrações simuladas. TypeScript e Vite passaram. Chrome passou em 1440 × 960 e emulação móvel 390 × 844, com reconexão, alteração dos parâmetros, juros zero, limite zero, gráfico, comparação com a API e atualização sem recarregar. Para validar os estados visuais de falha e insuficiência, o teste intercepta apenas essas respostas. O backend é testado também com banco sem histórico. O ensaio de atendimento usou um transporte WAHA simulado e duas janelas. Nenhuma chamada real à Luna, WhatsApp, sandbox ou instituição financeira foi validada nesta execução.

### Demonstração reproduzível

Acompanhe o [roteiro da venda](ENSAIO.md) pelo chat web. Aumente o custo, confirme a recusa de R$ 150 e agende por R$ 180. Observe o caixa, simule o recebimento e registre a realização. Abra Crédito em uma janela e altere Dinheiro em outra. Em Como calculamos, confira as contas em aberto e o mês que limita a parcela. A tabela mostra uma execução com 24 meses, taxa mensal de 2%, queda de 10%, parcelas atuais de R$ 500 e cobertura de 1,5. Valores em reais mudam com o dia, os atendimentos e os custos.

| Evento | Movimento líquido do mês | Menor caixa adverso | Parcela sustentável | Limite estimado |
|---|---:|---:|---:|---:|
| Inicial | 1.681,00 | 2.731,97 | 1.321,31 | 24.991,15 |
| Reserva | 1.681,00 | 2.703,34 | 1.302,22 | 24.630,09 |
| Adiantamento | 1.861,00 | 2.604,82 | 1.236,54 | 23.387,82 |
| Realização | 1.861,00 | 2.624,10 | 1.249,40 | 23.631,05 |
| Despesa de 50 aberta | 1.861,00 | 2.574,10 | 1.216,06 | 23.000,46 |
| Baixa dos 50 | 1.811,00 | 2.615,52 | 1.243,68 | 23.522,87 |
| Nova conta de 200, tela aberta | 1.811,00 | 2.415,52 | 1.110,34 | 21.000,88 |

O adiantamento tira o valor da agenda a receber. Apenas uma fração do caixa parcial entra na referência mensal. Por isso antecipar um recebimento pode diminuir a previsão futura. Ao realizar, o resultado aumenta R$ 45 e surgem R$ 135 a pagar. Na baixa, a conta deixa de pesar integralmente no primeiro mês e o desembolso reduz a referência de caixa.

Para isolar os efeitos, rode `.venv/bin/python -m pytest -q -s tests/test_credit.py`. Em bases temporárias diferentes, o acréscimo de R$ 600 à despesa paga de um fechamento reduziu o caixa adverso de R$ 2.898,66 para R$ 2.817,23 e o limite de R$ 27.093,06 para R$ 26.066,22. O cancelamento de um horário reduziu a previsão adversa de R$ 2.858,97 para R$ 2.835,66 e o limite de R$ 26.592,60 para R$ 26.298,67. A movimentação permaneceu em R$ 180.

## Dados e cálculo

1. **Data** — `app/credit_data.py` e `schema.sql`. A inicialização de demonstração cria uma única vez seis fechamentos anteriores com origem synthetic-v1, gerados a partir do catálogo e de hipóteses fictícias de volume e gastos. A chave é empresa e mês. Não se criam clientes ou lançamentos no livro. A migração adiciona tabelas sem substituir registros. Meses ausentes, incompletos, sobrepostos ao livro, futuros ou com campos obrigatórios inválidos impedem a estimativa. Na virada do mês é necessário um novo fechamento reconciliado. Esta versão não fecha meses automaticamente nem importa bases externas. Para um novo ensaio, use o servidor temporário. Nunca complete lacunas com zeros.
2. **Caixa** — receipts exclui adiantamentos. Somam-se advances e deduzem-se refunds. Receita realizada, captação, amortização e juros permanecem separados. O último serviço da dívida inicializa a hipótese editável de prestação constante. O livro corrente distingue Entrada, Adiantamento, Estorno, Saída, Receita, Custo e Despesa. Saídas ligadas a atendimentos são variáveis. As demais são tratadas como fixas. Compromissos em aberto, sem vencimento no modelo atual, pesam integralmente na primeira parcela. A reserva opcional e o piso devem ser informados juntos. Abaixo do piso a capacidade é zero.
3. **Forecast** — `app/forecast.py`. Para cada série, metade da referência vem da mediana inferior e metade da média com extremos substituídos pelos vizinhos. Aplica-se 10% do desvio negativo da média dos três últimos meses nas entradas, limitado a 3% da referência. Sem crescimento composto ou sazonalidade inferida. Entradas e custos pagos recebem um ajuste de um sexto da diferença entre o observado neste mês e a fração de referência transcorrida. O mês parcial nunca conta como fechamento. O horizonte começa no mês seguinte e mantém as premissas por 12 meses ou pelo prazo maior selecionado.
4. **Agenda** — ocupação em minutos sobre nove horas diárias por profissional do catálogo. Os horários futuros substituem a fração correspondente das entradas e custos variáveis. O custo da reserva é integral. O recebimento pendente é ponderado por realizados sobre encerrados, pagos sobre realizados e desconto de 20%. Sem observações, a contribuição de entradas é zero. Assume-se recebimento no mês do atendimento e transporte dos horários restantes do mês corrente para o primeiro período. Sem calendário de recebíveis, valores vencidos não são projetados. A margem, concentração por serviço e volatilidade relativa são descritivas. Não há identificação legítima para recorrência no ensaio.
5. **Risk** — `app/risk.py`. O caixa antes da dívida desconta operação, impostos, necessidade de giro, retiradas essenciais e compromissos. No adverso, a queda escolhida afeta as entradas ordinárias positivas. Na parcela da agenda aplica-se apenas a maior entre essa queda e 10% de cancelamentos adicionais. Custos operacionais sobem 3%. No otimista, entradas ordinárias positivas sobem 5%. São hipóteses de sensibilidade.
6. **Capital** — `app/capital.py`. Para cada mês contratado, calcula-se o máximo entre zero e o caixa adverso dividido pela cobertura menos a dívida. Usa-se o menor valor, inclusive zero. Centavos inteiros, taxas em pontos-base e Decimal no valor presente. O fator é `(1-(1+i)^(-n))/i` ou `n` a taxa zero. O principal é truncado e limitado ao pedido. A parcela média e o total são arredondados separadamente. O pedido aceita de zero a 99.999.999 centavos, prazo de 1 a 120 e taxa e queda de 0 a 10.000 pontos-base.
7. **Connect** — `app/connect.py` define somente um contrato futuro com resumo agregado. Sem transporte, bureau, KYC ou Open Finance.

## Contrato, acesso e limites

`POST /api/credit` preserva base, stress, quote, coverage e history. Acrescenta optimistic, projection, factors, policy, current e rastreabilidade. A cobertura opcional vai de 10.000 a 50.000, padrão 15.000. Dívida ausente devolve insufficient e gaps. Campos extras são recusados. O antigo helper Python de histórico fixo foi removido. Os testes de valor presente e dívida mantêm exemplos numéricos, enquanto os testes de limite comparam o pior mês e a API com a tela em vez de depender da tabela antiga.

Uso restrito à demonstração local de uma só empresa, orla-demo. Não existe seleção de empresa ou entrada de histórico pelo cliente. Não usar com operações reais. O acesso depende das barreiras locais existentes de origem, host e permissões do sistema. Não há autenticação multiempresa. A extração não envia textos, nomes, documentos, telefones, identificadores de clientes ou dados médicos ao cálculo. Não há treinamento. O livro e os fechamentos permanecem no banco local pelo ciclo do ensaio. Descarte bases e cópias arquivadas ao encerrar a finalidade.

Em `app/credit.py`, uma transação lê os agregados e grava entradas, parâmetros, versão, data, fatores e resultado em credit_audit. SHA-256 identifica o conteúdo e evita duplicação. A API reavalia o conteúdo em cada consulta. A tela aberta consulta após atualizações e descarta respostas obsoletas. A cada novo cálculo são removidas auditorias com mais de 90 dias. A trilha local não é imutável contra acesso direto ao arquivo.

Antes de produção, validar enquadramento, finalidade, base legal, revisão de decisões e retenção com assessoria especializada, conforme referências da [especificação](CREDIT-INTELLIGENCE.md). Uma instituição autorizada precisaria definir política, validar, decidir e contratar. Próximos passos incluem backtesting temporal com dados disponíveis na data de corte, erros de previsão por horizonte, comparação com referência simples e validação externa. PD, LGD e EAD dependem de desfechos suficientes, prevenção de vazamento temporal, calibração e governança. Não há evidência de precisão ou redução de inadimplência.
