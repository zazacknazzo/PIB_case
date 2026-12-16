# PIB Program — Ópria

**Nova demo de serviços:** execute `sh run-opria.sh --web` ou `sh run-opria.sh` (WhatsApp). Veja [roteiro e limites da Ópria](docs/OPRIA.md). A versão histórica de negociação de eletrônicos abaixo continua disponível com `./run.sh`.

## MVP histórico — Nexo

MVP local para demonstrar negociação de eletrônicos por WhatsApp ou chat web, com controle de margem, estoque e pedidos. Os produtos e parâmetros são exemplos fictícios. A sessão de WhatsApp é real quando conectada.

## Início rápido

Com Python 3.12+ e Node.js 22.12+ instalados, execute o chat web com um banco local novo na primeira inicialização.

```sh
git clone https://github.com/zazacknazzo/PIB_case.git
cd PIB_case
./run.sh --web
```

Abra [a central no navegador](http://127.0.0.1:8791/). O chat web funciona sem chaves de API. Para testar o WhatsApp, siga o [procedimento de pareamento](#pareamento).

![Pedido de demonstração no chat web com margem de 20% e estoque atualizado](docs/pedido-demo.png)

## O que foi validado

O teste em duas janelas do Chrome cobriu a atualização de custo por WebSocket, recusa da proposta antiga, confirmação do novo valor, baixa de estoque e recebimento simulado. A suíte automatizada também cobre mensagens repetidas e concorrência pela última unidade.

O teste real de WhatsApp confirmou pareamento e troca de mensagens. Durante o ensaio, o formato do recibo do NOWEB impediu o fechamento dos pedidos. A correção passou nos testes com transporte simulado e ainda precisa de uma compra completa pelo aparelho. OpenAI, Omie e Asaas também foram testados apenas com respostas simuladas.

## Apresentação de 90 segundos

Abra [Central de vendas](http://127.0.0.1:8791/) no Mac. Projete apenas essa aba. Use o participante autorizado no WhatsApp ou clique em **Chat web**. Os dois canais mantêm propostas independentes.

1. Em **Catálogo → Fone Aura → Editar**, comece com custo R$ 300, tabela R$ 499, margem mínima de 20%, taxa de 5% e estoque disponível. Volte a **Operação**.
2. Envie **Consegue o fone por 450?**. Aguarde a resposta. O piso é R$ 400 e a contribuição é R$ 127,50 por unidade, ou 28,3%.
3. Em **Alterar custo e limites**, mude somente o custo para R$ 360. A tela recalcula o piso para R$ 480 e a margem para 15%. A proposta antiga continua no histórico.
4. Responda **CONFIRMO** no mesmo canal. A proposta perdeu a validade financeira e é recusada sem baixar estoque. Faça uma nova oferta com **Fone por 480?**. Aguarde o resumo e envie **CONFIRMO**.
5. Abra **Pedidos**. O pedido de R$ 480 tem contribuição de R$ 96 e reduz o estoque em uma unidade. **Simular baixa** registra um recebimento fictício. Quando o Asaas Sandbox estiver configurado, a tela passa a mostrar o ID da cobrança e a ação **Conciliar**.


## Execução

Ambiente usado em 15/12/2026: Mac arm64, Python 3.14, Node 26, Docker Desktop, Compose, WAHA Core NOWEB 2026.11.1 e Chrome. Use Python 3.12 ou superior e Node 22.12 ou superior. O modelo local requer macOS com Apple Intelligence disponível e as ferramentas Swift. Há contingência por regras, identificada em cada resposta.

No Terminal, dentro desta pasta, execute

```sh
./run.sh
```

O comando cria o ambiente Python, instala as dependências, gera segredos locais somente na primeira execução, compila a interface e inicia WAHA e FastAPI. O banco fica em `runtime/pib.sqlite3`. A aplicação usa um único processo, em 127.0.0.1:8791. A API do WAHA fica em 127.0.0.1:3187. Evite iniciar outra cópia na mesma porta. Para rodar apenas o chat web com o webhook desativado, use `./run.sh --web` com o servidor anterior parado. Esse modo ainda usa os provedores configurados no .env.

Para parar o servidor no Terminal, use Ctrl+C. Para parar apenas o contêiner deste projeto sem apagar a sessão, use `docker compose stop`. O pareamento fica no volume exclusivo `pib-nexo-1215_whatsapp_pib`. Não monte volumes de outros projetos. Evite executar duas cópias simultaneamente na mesma instalação Docker.

## Pareamento

Em uma instalação limpa, rode `python3 init.py`. No arquivo `.env` gerado, edite `PIB_ACCOUNT` com o número de teste e `PIB_ALLOWED` com os participantes separados por vírgulas. Use DDI e DDD, somente dígitos, sem espaços. A conta do robô e os participantes devem ser diferentes. Não use as variáveis de outra aplicação. Após alterar o arquivo, reinicie o servidor com `./run.sh`.

1. Com o Docker iniciado, abra [pareamento privado](http://127.0.0.1:8791/parear). O QR é atualizado automaticamente. Mantenha a tela fora do projetor.
2. No celular exclusivo de teste, abra WhatsApp → Aparelhos conectados → Conectar um aparelho. Leia o QR. Feche a aba ao aparecer **Conta verificada**.
3. Em **Operação**, confira **WhatsApp · Conectado**. Envie uma mensagem direta de texto pelo segundo celular autorizado. O painel não faz disparos. O cliente pode enviar **SAIR** e **VOLTAR**. A pausa não cancela pedido já concluído.
4. Se aparecer **Conta bloqueada**, desvincule o aparelho incorreto pelo próprio celular. O servidor não autoriza a conta divergente. Se o QR expirar, recarregue a página privada. No fim do evento, pare o serviço e desvincule o aparelho pelo celular se não quiser manter o acesso.

Configuração validada no Docker Desktop do Mac. O webhook usa `host.docker.internal` e segredo dedicado. Não exponha o painel à internet, à LAN ou a túneis. O chat web é uma ferramenta local do apresentador. A sessão Core chama-se `default` apenas dentro do contêiner exclusivo. O WAHA usa o WhatsApp como aparelho conectado e não é a API oficial da Meta.

## Decisões e limites

- Um SKU por pedido. O cliente pode pedir, por exemplo, **2 fones por 450 cada**. A proposta dura dez minutos. Use a confirmação explícita imediatamente depois de uma proposta vigente. Qualquer nova mensagem substitui a proposta anterior. Um simples “sim” não basta.
- Cálculos em centavos e taxas em pontos-base. Piso em centavos = arredondar para cima `custo × 10000 / (10000 − taxa − margem mínima)`. A contribuição = preço menos custo e taxa variável. A regra utiliza frações exatas até registrar o total monetário. A margem não considera despesas fixas. Acima do preço de tabela, aplica-se a tabela. Quando o piso supera a tabela, o produto é bloqueado.
- A IA classifica intenção e produto. Na ausência de oferta numérica, um pedido de desconto reduz em 5% o último valor válido ou o de tabela, limitado pelo piso. Respostas comerciais usam texto controlado, e os valores vêm exclusivamente do motor de regras. A IA não confirma compras. A edição de custo vale para propostas abertas e não altera pedidos concluídos.
- Confirmação, estoque e pedido compartilham uma transação SQLite. Cada entrada é identificada por conversa e ID de mensagem. A mesma entrada não gera outra resposta em um reinício. Diante de um envio incerto, não há reenvio automático. Uma falha de processo no meio de uma operação pode deixar uma pendência para conferência. **Aceito pelo WAHA** indica aceitação pelo serviço. Para verificar recibos recentes, execute `.venv/bin/python reconcile.py` e recarregue a tela. O comando não reenvia nem reabre ofertas.
- SQLite guarda conversas locais. O volume NOWEB guarda a sessão e pode conter histórico sincronizado do aparelho de teste. Essas duas áreas ficam fora do Git. A interface exibe até 120 turnos e 100 eventos, e o histórico persiste no banco. WAHA requer conta verificada, remetente autorizado e texto direto recente. Há validação por LID e consulta do telefone ao WAHA. Em uma lista com mais de um participante, a visualização prioriza o último contato.
- Os pedidos desta demonstração não emitem nota fiscal, não reservam frete nem executam expedição.

## Provedores opcionais

Use credenciais emitidas para o PIB. Preencha somente o arquivo privado e reinicie. Estas configurações habilitam chamadas de rede. Os adaptadores externos foram testados com HTTP simulado. As contas externas não foram validadas.

| Serviço | Configuração no .env | Comportamento |
|---|---|---|
| [OpenAI](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=responses) | `PIB_OPENAI_KEY`, opcionalmente `PIB_OPENAI_MODEL` | Classificação estruturada via Responses com store=false. Envia o texto atual com mascaramento básico de contatos. Pode haver consumo pago. Sem chave, usa o modelo Apple se disponível. Em falha, usa regras. |
| [Omie](https://developer.omie.com.br/service-list/) | `PIB_OMIE_TEST=true`, `PIB_OMIE_KEY`, `PIB_OMIE_SECRET`, `PIB_OMIE_CUSTOMER`, `PIB_OMIE_ACCOUNT`, `PIB_OMIE_CATEGORY`, `PIB_OMIE_SKUS` | Use exclusivamente uma empresa de teste. O sinalizador não cria um sandbox. Cadastre IDs válidos do cliente fictício, conta, categoria e produtos. Exemplo de formato de mapeamento fictício: `AURA=101,PULSE=102,ORBIT=103,WAVE=104`. Importa preços por **Integrações → Atualizar preços** via ConsultarProduto. Exporta novos pedidos automaticamente via IncluirPedido. Não sincroniza custos ou estoque remoto. |
| [Asaas Sandbox](https://docs.asaas.com/reference/criar-nova-cobranca) | `PIB_ASAAS_KEY`, `PIB_ASAAS_CUSTOMER` | Cliente de teste já cadastrado. Usa somente api-sandbox.asaas.com. Novos pedidos geram cobrança Pix de teste. Marque a cobrança como paga na interface sandbox, depois clique em **Conciliar**. O servidor confere ID, referência, cliente, valor e estado. Não há webhook de baixa. |

A configuração de um provedor não prova que ele está conectado. As chaves de teste devem pertencer a contas específicas, e o usuário deve conferir a empresa do Omie antes de habilitar a exportação. Um resultado ambíguo exige verificação pela referência do pedido no provedor antes de qualquer nova operação. Pedidos antigos não são exportados automaticamente.

## Testes

Depois da instalação, execute na raiz

```sh
.venv/bin/python -m pytest -q
(cd web && npm run build)
```

Para testar duas janelas Chrome com SQLite temporário e sem o WAHA real, inicie em outro terminal

```sh
.venv/bin/python -m tests.browser_server
```

Em seguida, execute `(cd web && node e2e.mjs)`. As capturas ficam em `runtime/browser/`. Reinicie o servidor temporário a cada rodada para voltar ao estoque inicial. A porta 8792 é usada apenas neste teste. Os testes de contratos usam transporte simulado, sem chaves.
