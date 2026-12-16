# ópria.

Seu negócio, sob controle. Demonstração do PIB Program com a Clínica Orla, equipe e operações fictícias. [Roteiro de 105 segundos](docs/ENSAIO.md) · [Especificação](docs/OPRIA.md) · [Ordem de implementação](docs/CODEX-HANDOFF.md) · [Versão anterior](docs/NEXO-HISTORICO.md).

## Abrir no Mac

Use Python 3.12+, Node 22.12+ e Chrome. Para WhatsApp, use Docker Desktop com Compose. Execute na raiz deste checkout.

```sh
./run.sh
```

Abra [Ópria](http://127.0.0.1:8791/). O comando cria o ambiente Python, prepara o frontend, inicializa o arquivo privado se ausente e usa apenas 127.0.0.1. Não exponha por túnel, LAN ou servidor público. O painel local é de operador e não tem contas com senha. Apenas um processo por vez deve receber o webhook do PIB.

Para usar só o navegador, inicie com `./run.sh --web`. Essa opção desativa o canal WhatsApp. Os outros adaptadores seguem a configuração local. Em **Conversas**, selecione **Chat web**. Não há dependência de provedores pagos. Com a chave do PIB configurada, o GPT-6 Luna interpreta e escreve as respostas. Sem chave, o Mac tenta o modelo Apple local compilado com Swift. As regras mantêm o atendimento básico quando a geração falha.

## WhatsApp do PIB

- Use exclusivamente a conta de teste e participantes autorizados. Com o arquivo `.env` já existente, preserve suas chaves. Na primeira instalação, `.venv/bin/python init.py` após criar o ambiente ou `./run.sh --web` gera as chaves, se o arquivo não existir. Pare o modo web antes de iniciar normalmente.
- Preencha `PIB_ACCOUNT` com o número internacional só com dígitos e `PIB_ALLOWED` com os números autorizados separados por vírgulas, sem espaço. Não inclua o remetente. Nunca use dados de pacientes. Os campos `PIB_HOOK_SECRET` e `PIB_WAHA_KEY` devem ter pelo menos 32 caracteres e coincidir com os do contêiner exclusivo. O script preserva o contêiner existente. Uma mudança de chaves requer sincronizar sua configuração com o serviço.
- Em [pareamento privado](http://127.0.0.1:8791/parear), fora da projeção, use **Aparelhos conectados** no WhatsApp de teste se aparecer o QR. Feche a página ao verificar a conta. WAHA NOWEB usa aparelho conectado e não é a API oficial da Meta.
- O remetente autorizado inicia a conversa. A aplicação confere segredo, sessão, conta, LID ou telefone, direção e idade de até 180 segundos. Não atende grupos nem mídias. SAIR pausa e VOLTAR reabre. A consulta “minha reserva” só usa a própria conversa.
- `Aceito pelo WAHA` indica aceite do transporte. A rotina consulta recibos recentes e só registra entrega ou leitura com correspondência única de texto, conversa e hora. Para consultar manualmente rode `.venv/bin/python reconcile.py`. Um envio incerto não é repetido e invalida a proposta. Uma reserva já gravada permanece no painel se a resposta falhar. Confira antes de repetir.
- O volume Docker guarda a sessão. O banco `runtime/opria.sqlite3` guarda as conversas e registros locais. Ambos são privados. Não copie o diretório de trabalho inteiro para outro computador. Distribua somente os arquivos rastreados por Git.

## Responder pelo site

1. Abra **Conversas** e selecione a conversa iniciada pelo contato autorizado no WhatsApp.
2. Clique em **Assumir conversa**. Isso encerra propostas em aberto e pausa a Lia só nesse contato, inclusive após fechar o painel. Reservas confirmadas permanecem intactas.
3. Escreva a mensagem e envie. O envio é real no WhatsApp. Confira o estado abaixo da resposta antes de tentar novamente. Durante o atendimento da equipe, as mensagens ficam fora do modelo e não geram reservas ou lançamentos automáticos. SAIR bloqueia o envio até o cliente escrever VOLTAR.
4. Selecione **Devolver à Lia**. Ela volta a responder a partir da próxima mensagem do cliente.

Para ensaiar localmente, envie uma mensagem em **Chat web · cliente**. Abra **Chat web · equipe** em outra janela e assuma a conversa. Os dois modos são do painel privado de demonstração. Nunca compartilhe o painel com clientes.

## Lia, a recepcionista virtual

O WhatsApp e o chat web usam o mesmo atendimento. A Lia interpreta o pedido e consulta o catálogo, a agenda e a negociação daquela pessoa. Pode sugerir dois horários livres, entender “o segundo” e rever uma proposta. A resposta em português é gerada pelo modelo com os fatos comerciais autorizados. A aplicação confere preços, nomes, dia e horários e os revalida ao gravar. Se os dados mudarem durante a chamada, a mensagem gerada é descartada.

**Conversas** mostra “GPT-6 Luna · conversa” para texto gerado e aceito e “GPT-6 Luna · interpretação” quando o modelo interpretou e o sistema escreveu. “Regras” inclui o recibo de reserva, comandos diretos e contingência. A indicação do modelo é independente do recibo do WhatsApp.

A conversa pode usar até quatro trocas recentes da mesma pessoa, dentro de 30 minutos. O envio externo inclui trechos da conversa com mascaramento básico de contatos. Não use dados pessoais, médicos nem credenciais na demonstração. A pausa e a retomada delimitam o histórico. As chamadas usam `store=false`. Isso não é garantia de retenção zero pelo provedor.

Exemplo de ensaio com dados fictícios

1. “Oi, queria relaxar amanhã à tarde. O que você sugere?”
2. Selecione um dos horários sugeridos dizendo “O segundo seria ótimo”.
3. “Tem como melhorar esse preço?”
4. Confira os termos e diga “Sim, pode marcar”. O sistema confere a agenda e a margem novamente. Um “sim” isolado só pode concluir uma proposta vigente imediatamente após uma pergunta de reserva gerada e validada, com envio aceito. Ao escolher horário, essa palavra sozinha não cria uma reserva.

## Operação

A agenda local é a única fonte de reservas. A clínica fictícia funciona das 9h às 18h, em intervalos de 30 minutos, até 90 dias à frente, no fuso de São Paulo. O profissional informado em cada serviço é a chave da disponibilidade. Reutilize o mesmo nome para serviços da mesma pessoa. O catálogo fica no botão de ajustes. Para serviços novos, use o nome completo no chat.

Uma proposta vence em 10 minutos. CONFIRMO revalida a disponibilidade, a duração, o profissional e a margem sob transação SQLite imediata. O piso é arredondado para cima em centavos. O motor considera a taxa proporcional antes de arredondar a comissão na reserva. A edição do catálogo não altera reservas confirmadas. As referências A e D identificam o atendimento e a conta, respectivamente.

A reserva gera um valor a receber. O recebimento anterior à realização entra como adiantamento. A realização reconhece receita e gera um custo variável a pagar. A baixa desse custo altera apenas a movimentação. Uma despesa operacional registrada já foi incorrida e só vira saída na baixa. O mês segue a hora do evento. As contas pendentes abrangem todos os períodos. Para demonstrar amanhã hoje, a realização simulada usa o instante do clique. Uma reserva não realizada e sem cobrança pode ser cancelada. Para um adiantamento simulado, estorne primeiro e cancele. Não há estorno externo automatizado.

Em **Crédito**, arraste a barra ou toque no valor para digitar. Escolha o prazo ou use **Outro** para simular de 1 a 120 meses. Em **Ajustar**, altere a taxa, as parcelas atuais e a queda das entradas. Se o valor escolhido exceder a capacidade calculada, a tela indica a redução e usa o máximo estimado enquanto esse cenário estiver ativo.

O exemplo inicial usa R$ 15 mil em 24 meses. A tela mostra a parcela média arredondada. O total usa o valor sem arredondamento intermediário. **Impacto no caixa** mostra quanto sobraria ou faltaria depois das parcelas atuais e da nova parcela. Expanda **Como calculamos a estimativa** para comparar o histórico com a queda simulada.

O [motor prospectivo de crédito](docs/CREDITO-V1.md) combina seis fechamentos sintéticos persistidos, caixa parcial, compromissos e agenda agregada. A parcela sustentável respeita o mês mais apertado do cenário adverso. O histórico precisa estar completo e sem sobreposição com o livro de movimentações. Não há oferta, concessão ou envio a instituições.

## Integrações opcionais

Use somente chaves do PIB. Deixe os campos vazios para a demonstração local.

| Integração | Contrato disponível |
|---|---|
| OpenAI | `PIB_OPENAI_KEY` e `PIB_OPENAI_MODEL` ativam a interpretação e a redação com o modelo padrão `gpt-6-luna`. Em geral são até duas chamadas por turno com custo de API. A chave deve ficar apenas no arquivo local ignorado pelo Git. O motor nunca delega cálculos ou autorização ao modelo. |
| [Asaas Sandbox](https://docs.asaas.com/reference/obter-qr-code-para-pagamentos-via-pix) | `PIB_ASAAS_KEY` e `PIB_ASAAS_CUSTOMER` habilitam **Gerar Pix de teste** e **Consultar Pix**. Só usa o host sandbox. Consulta o código de teste quando disponível. O recebimento exige GET com ID, referência, cliente, tipo, valor e estado RECEIVED correspondentes. Falha ambígua de criação exige conferência manual. Não pague um Pix real. |
| [Omie Serviços](https://app.omie.com.br/api/v1/servicos/servico/) | Com `PIB_OMIE_TEST=true`, chave e segredo de empresa exclusivamente de teste, execute `.venv/bin/python verify_adapter.py omie 7` substituindo 7 pelo ID do serviço. Só consulta e valida o cadastro. Não importa produtos nem emite documentos. |
| [Google Calendar](https://developers.google.com/workspace/calendar/api/v3/reference/freebusy/query) | `PIB_GOOGLE_TEST=true`, `PIB_GOOGLE_TOKEN` e `PIB_GOOGLE_CALENDAR` de calendário secundário exclusivo de teste. `.venv/bin/python verify_adapter.py google 34` consulta ocupação e tenta criar uma [cópia privada](https://developers.google.com/workspace/calendar/api/v3/reference/events/insert) do agendamento A34, sem convidados, dados de cliente ou bloqueio de horário. É uma fotografia estática, sem sincronização ou atualização posterior. |

## Ensaios e recomeço

Pare o servidor com Ctrl+C. Execute `.venv/bin/python reset_demo.py` e depois `./run.sh`. O reset recusa a execução com a porta ocupada, arquiva a base anterior em `runtime/archives` e prepara nova base fictícia. Não altera o volume WhatsApp, o .env ou a base do Nexo. Evite reiniciar durante propostas ou cobranças pendentes. O reset também arquiva a memória de duplicatas do ensaio. Para retomar um arquivo, pare o servidor, arquive o ensaio atual e restaure uma cópia da base desejada.

```sh
.venv/bin/python -m pytest -q
(cd web && npm run build)
.venv/bin/python -m tests.browser_server
# Em outro terminal, com uma base temporária nova por execução
(cd web && node e2e.mjs)
```

O servidor de teste temporário usa a porta 8792, sem WhatsApp nem chaves. As capturas saem em `runtime/browser`. O ensaio em Chrome usa duas janelas e emulação móvel. Os testes históricos usam o motor de referência em `tests/legacy` e o transporte WAHA compartilhado. A aplicação ativa não importa módulos de teste.


Para testar a resposta manual em duas janelas, inicie `.venv/bin/python -m tests.desk` e execute `(cd web && node desk.mjs)` em outro terminal. A porta 8793 usa uma base descartável e simula o WAHA sem acessar a conta real.

## Demonstração compartilhável

Para compartilhar temporariamente, direcione um túnel HTTPS à porta local 8796 e rode `.venv/bin/python -m app.public_demo HOST`, substituindo HOST pelo domínio público sem protocolo ou barra. O computador e o túnel precisam permanecer ativos. Cada navegador recebe uma base temporária própria com dados fictícios, até 100 sessões. Na próxima requisição após uma hora sem conexão ativa, a base expirada é descartada. Esta opção exige o frontend compilado. Não publique a porta privada 8791.

Na instância privada configurada com os números e chaves do PIB, entre em Configurações → Integrações → Conectar WhatsApp. Escaneie o código em Aparelhos conectados. Quando a conta já estiver verificada, a tela mostra Conectado e dispensa o QR. A demonstração pública usa o chat web e bloqueia o acesso ao pareamento.
