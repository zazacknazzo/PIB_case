# Ópria pública | PIB Program

A página inicial fica em `/` e o telão em `/?telao`. As duas vistas compartilham o cookie do mesmo navegador. Use outro perfil para uma sessão independente. Reiniciar substitui somente a base temporária do visitante. Use dados fictícios.

## Ensaio de 75 segundos

- **0–10 s** — Abra o telão, clique em Reiniciar e no ícone de tela cheia. “Vou começar pelo que a cliente vê quando quer marcar um horário.”
- **10–25 s** — Escolha Limpeza de pele amanhã às 14h e depois Você consegue melhorar esse preço? “A clínica cobra R$ 180. A Ópria consulta a agenda e negocia dentro da margem. Chegamos a R$ 171.”
- **25–40 s** — Toque em Quero confirmar meu agendamento. “A reserva gera R$ 171 a receber e R$ 83,25 de contribuição prevista. Ainda não entrou dinheiro.”
- **40–50 s** — Abra Ver agenda e financeiro. Aponte a reserva destacada e o total a receber. “A empresa já enxerga a operação sem redigitar a venda.”
- **50–65 s** — Abra Capital. Leia a parcela sustentável e o limite na tela. Lance a manutenção de R$ 350 uma única vez. Mostre o valor anterior, o atual e a diferença.
- **65–75 s** — “A despesa aperta o caixa do primeiro mês. O modelo recalcula quanto cabe pagar. É uma simulação, sem concessão de crédito.” Exiba o QR.

O tempo é uma orientação de fala. O teste de navegador valida os cliques. Os valores estimados variam com a data e as operações da sessão.

## Operação

Na raiz, com Python 3.14, Node compatível com o Vite do projeto, npm e cloudflared instalados, prepare o ambiente antes de ir ao evento.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
(cd web && npm ci && npm run demo && npm run build)
.venv/bin/python -m app.public_demo localhost:8798 8798
```

Mantenha o processo local e abra http://localhost:8798/?telao neste computador em uma segunda aba. Fontes, interface, regras, histórico e projeções rodam localmente. Com falha de internet, mude para essa aba, reinicie e repita os passos. A sessão é independente. Sem conexão a plateia perde o acesso remoto. Se o computador falhar, use as capturas salvas em outro dispositivo.

Para iniciar uma **nova** publicação, em outro terminal, use uma configuração vazia dedicada. Não aponte o túnel para o painel privado, o WhatsApp ou o servidor de desenvolvimento.

```sh
config=$(mktemp)
echo '{}' > "$config"
cloudflared tunnel --config "$config" --url http://127.0.0.1:8797 --protocol http2 --no-autoupdate
```

Copie apenas o host atribuído pelo túnel, sem protocolo nem barra, e execute em outro terminal.

```sh
.venv/bin/python -m app.public_demo HOST_ATRIBUIDO 8797
```

Espere a propagação DNS. Valide pela rede móvel e atualize os QR Codes se a URL mudou. Mantenha o computador ligado à tomada, com tampa aberta, sessão do sistema ativa, internet e processos em execução. Reiniciar apenas a API preserva o endereço enquanto o túnel continua ativo, mas apaga todas as sessões. Um novo túnel temporário gera outro endereço. Não há garantia de disponibilidade.

## Arquitetura e limites

O build público em web/public-dist é separado do painel. O gateway valida origem, host, métodos e rotas e recusa WebSocket público. Cada sessão usa SQLite temporário, cookie HTTPS HttpOnly e operações serializadas. A versão localhost usa cookie próprio. Um processo guarda até 180 sessões em memória, aceita 150 novas por minuto e 120 chamadas de API por sessão por minuto. O corpo de escrita é limitado a 8 KiB. Após 30 minutos de inatividade, a próxima requisição ao servidor descarta sessões vencidas. Os limites configurados não equivalem à capacidade medida. Evite vários workers sem afinidade de sessão. Não há proteção distribuída contra saturação.

O ambiente usa o mesmo motor comercial em modo Regras. Não carrega .env, credenciais de IA, mensageria ou pagamentos. Consumo de IA externa igual a zero. Sem assistente financeiro generativo. A simulação inclui seis meses sintéticos, dívida mensal constante, taxa de 1,8% ao mês, cobertura 1,5 e queda adversa de 10% ou 15%. A variação de custo de cada serviço considera 40 novas vendas mensais fora da agenda, hipótese demonstrativa próxima do volume do histórico. O ajuste entra na projeção auditada, sem reescrever custos contratados. A nova despesa entra como conta a pagar. O cancelamento remove a reserva e altera o histórico de realização. O valor simulado fica limitado à capacidade calculada pelo motor existente.

## Validação em 17/12/2026

98 testes pytest passaram, incluindo timeout simulado de IA, origem, sessão, reset, cotas, despesas, crédito e confirmação. Builds público e privado passaram. A regressão privada em Chrome cobriu reconexão WebSocket e financeiro em instância temporária. Na URL HTTPS, Playwright executou WebKit com perfil iPhone 15, Chrome com perfil Pixel 7, Chrome 1440 × 900 e Chrome 1920 × 1080. São emulações e janelas de navegador. Nenhum aparelho físico foi usado. Sondas externas Globalping em São Paulo e Buffalo receberam HTML com HTTP 200 em 637 e 734 ms. As sondas não executam JavaScript. Oito rotas privadas ou indisponíveis retornaram 403, incluindo pareamento, webhook, Pix e resposta manual.

Na sessão de teste, após a reserva o limite era R$ 14.948,29. A manutenção de R$ 350 reduziu o limite a R$ 12.450,05. O custo da limpeza passou de R$ 45 para R$ 50 e o limite caiu para R$ 10.979,74. O cancelamento levou a R$ 10.768,72. Sob queda de 15%, a estimativa passou a R$ 3.629,47 em 12 meses e R$ 6.559,49 em 24. O reset recuperou os valores financeiros originais.

### Carga progressiva via HTTPS

| Sessões | Requisições | Erros | Mediana | p95 | Máxima | Duração |
|---:|---:|---:|---:|---:|---:|---:|
| 10 | 60 | 0 | 153 ms | 390 ms | 403 ms | 1,34 s |
| 30 | 180 | 0 | 155 ms | 508 ms | 535 ms | 1,51 s |
| 50 | 300 | 0 | 217 ms | 591 ms | 608 ms | 1,89 s |
| 100 | 600 | 0 | 348 ms | 1.003 ms | 1.021 ms | 2,83 s |

O gerador rodou no Mac do servidor, passando pelo endereço HTTPS público. As etapas reutilizaram as sessões das anteriores. Cada visitante abriu a página, consultou o estado, pediu um horário, lançou uma despesa distinta, conferiu a alteração e calculou crédito. Não foram 100 navegadores baixando todos os recursos ao mesmo tempo. Sem teste prolongado ou de pico acima de 100. No teste local, p95 de 133, 484, 337 e 690 ms, respectivamente, com zero erros e uma requisição de 5.035 ms na primeira etapa.

### Repetição

Com o build pronto, Chrome instalado e um servidor dedicado aos testes, execute os comandos abaixo. A carga ocupa as sessões até a expiração ou reinício. Não rode durante a apresentação.

```sh
.venv/bin/python -m pytest -q
(cd web && npx playwright install webkit)
mkdir -p evidencias
node web/public-test.mjs http://localhost:8798 evidencias
.venv/bin/python tests/load_demo.py http://localhost:8798
```
