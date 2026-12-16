# Ópria | Especificação de produto — PIB Program

**Estado:** especificação para implementação pelo Codex; não representa funcionalidades já entregues. Apresentação prevista para 17/12/2026.

## 1. Produto e tese

Ópria é uma plataforma de gerenciamento inteligente de vendas e finanças para pequenas empresas brasileiras de serviços, com expansão para crédito produtivo embarcado. Público inicial: clínicas de estética, salões, barbearias e profissionais autônomos com estrutura administrativa enxuta. O empreendedor entende seu negócio, mas não deve precisar de formação financeira, treinamento longo ou domínio de ERP para operar a plataforma.

Proposta de valor: o atendimento é o meio de captura e execução comercial; a gestão financeira é o produto; a rentabilidade é o objetivo; o crédito é a expansão.

O agente atende no WhatsApp, consulta serviços e agenda, negocia dentro de limites econômicos, confirma agendamentos e registra a operação financeira. A plataforma transforma esses eventos em controle de receitas, despesas, recebimentos, margem e fluxo de caixa, e utiliza os dados para orientar as próximas negociações. Integração com sistemas existentes é preferível à substituição deles.

Diferenciação pretendida: especialização vertical em serviços, automação financeira na origem das vendas e retroalimentação entre dados financeiros e decisão comercial. Não afirmar exclusividade; Trinks, Avec, Cosmo, Jota, Fresha e outros já oferecem capacidades relacionadas. A vantagem informacional longitudinal e a redução de trabalho manual precisam ser demonstradas e validadas.

## 2. Experiência e identidade

Marca: **Ópria**; assinatura sugerida: "Seu negócio, sob controle." Wordmark em minúsculas (ópria.), sem depender de logo externa. Identidade minimalista, premium, acolhedora e sem aparência de painel técnico.
- Fundo #F7F8F4; verde profundo #193F35; destaque suave #DCE9D9; texto #202622. Tipografia sans-serif legível, hierarquia clara, espaçamento generoso e contraste adequado.
- Mobile-first, desktop igualmente bem resolvido para projeção. Quatro destinos: Início, Agenda, Dinheiro, Crédito. Navegação inferior no celular, layout desktop adaptado. Nada de excesso de cards, gráficos ou animações decorativas.
- Linguagem direta: "Entrou", "Saiu", "A receber", "A pagar", "Resultado do mês", "Quanto sobra de cada venda", "Crédito para crescer". Não expor termos como DSCR, DRE e WebSocket na experiência principal; explicações e detalhes podem ficar em seções expansíveis.
- Botões claros, áreas de toque confortáveis, estados de carregamento/erro/vazio, foco acessível e formato brasileiro de dinheiro, data e hora. Mostrar o estado real da integração sem confundir o usuário.
- Configurações discretas para catálogo, profissionais, custos, taxas e integrações; manter ferramentas de debug e pareamento fora do fluxo principal e da projeção.

## 3. Quatro páginas

**Início:** dinheiro registrado (não chamar de saldo bancário sem conciliação e saldo inicial), entradas/saídas no mês, resultado, recebimentos pendentes, atendimentos de hoje, próximos horários e uma observação útil fundamentada nos dados. Atualização ao vivo.

**Agenda:** lista diária/semanal dos atendimentos por profissional; horários disponíveis; status agendado, realizado, cancelado; confirmar realização, consultar pagamento, cancelar sob regras consistentes. Cadastro/edição simples de serviços, duração, preços, custos de insumos e comissões. A agenda local é contingência funcional; adaptador para integrar agendas existentes.

**Dinheiro:** entradas e saídas efetivas, contas a receber e a pagar, lançamento de despesas e baixa explícita, resultado gerencial mensal, contribuição por serviço. Separar caixa de competência, valor contratado de realizado e recebido. Permitir consultar origem dos lançamentos. O usuário não precisa registrar manualmente as vendas originadas pelo agente.

**Crédito:** estimativa explicável de capacidade de financiamento baseada em histórico econômico fictício, com prazo, taxa hipotética, dívidas existentes, capacidade mensal e cenário de estresse. Mostrar os fatores considerados; nunca anunciar aprovação ou disponibilidade real. Sem dados médicos, sem instituição parceira inventada, sem contratação real.

## 4. Regras operacionais e financeiras

- Serviço: nome, duração, preço de tabela, custo variável fixo por atendimento, comissão/taxa proporcional, margem mínima e profissional habilitado.
- Agenda: consultar disponibilidade antes de oferecer; confirmar com autorização explícita do cliente, revalidar margem e horário no momento da confirmação. Usar transação para impedir duplo agendamento.
- Estados independentes: proposta → agendamento confirmado → serviço realizado/cancelado; pagamento pendente/recebido/estornado conforme evidência. Agendar não reconhece receita nem caixa. Um sinal recebido antes da realização é adiantamento, não receita realizada.
- Registrar valores em centavos e percentuais em pontos-base, sem cálculo monetário pelo LLM. Margem de contribuição = preço menos custos variáveis monetários e comissões/taxas proporcionais; preço mínimo = custo monetário / (1 − taxas − margem mínima), arredondado para cima. Validar denominador e bloquear propostas inviáveis.
- Guardar snapshot de valores e custos da operação confirmada. Alterações de custo revalidam propostas abertas, não reescrevem o histórico.
- Resultado gerencial = receita de serviços realizados − custos variáveis reconhecidos − despesas operacionais incorridas; não duplicar os custos. Fluxo de caixa = saldo inicial informado + recebimentos efetivos − pagamentos efetivos. Se faltar saldo inicial ou abrangência, chamar de movimentação registrada. Despesa prevista não é pagamento.
- Idempotência para webhooks, confirmação de agendamento, criação de cobrança e conciliação. Verificar identificação, valor e estado junto ao provedor. Falha de comunicação não equivale a pagamento concluído.
- IA: interpretar linguagem natural, consultar ferramentas e responder de forma curta; backend é a autoridade para valores, agenda e execução. Nunca permitir que instruções de cliente alterem regras, revelem dados financeiros internos ou confirmem compras sem autorização.

## 5. Crédito embarcado e modelo de negócio

Vertical SaaS por assinatura e futura receita de originação de crédito via instituição financeira autorizada. Capital inicial disponível no case: R$100 mil. Meta estratégica proposta: buscar parceria e iniciar piloto em até 90 dias, condicionado à contratação, dados e homologação. Não utilizar o capital de desenvolvimento como carteira de empréstimos nesta etapa.

Dados econômicos potenciais: histórico de recebimentos, margem, despesas, obrigações, recorrência, cancelamentos e receita futura agendada. Importação retroativa autorizada pode acelerar a construção de histórico. Não usar dados pessoais de consumidores desnecessários nem informações sensíveis de pacientes. Análise final e concessão ficam com a instituição parceira. Nenhuma parceria ou capacidade preditiva está validada.

Simulação técnica: calcular caixa mensal disponível ao serviço da dívida a partir de histórico completo e cenário de estresse; parcela adicional = máximo entre zero e caixa disponível dividido pela cobertura mínima menos parcelas existentes. Para parcelas fixas, valor presente = parcela × (1 − (1 + taxa mensal)^(-prazo))/taxa mensal; em taxa zero, parcela × prazo. Usar cobertura hipotética de 1,5x, parâmetros visíveis e valores fictícios. Não confundir margem com caixa nem agenda com receita garantida. Se faltarem dados, informar insuficiência, não inventar limite. Sem score arbitrário, IOF ou CET apresentado como proposta real.

## 6. Escopo da demo

P0: WhatsApp via WAHA real com número exclusivo de teste e contingência web; IA conversacional; serviços/agenda; margem e revalidação; registros financeiros automáticos; pagamentos e realização identificados; dashboard ao vivo; simulação de crédito; ensaio completo.

P1 condicionado a credenciais e tempo: Asaas Sandbox (cobrança e conciliação), uma integração externa de agenda e/ou Omie para serviços. Interfaces de adaptação sem dependência obrigatória para rodar demo. Nunca apresentar mock como integração real. Pagamento automatizado a fornecedores, Open Finance, concessão efetiva de empréstimos, multi-tenant avançado, múltiplos ERPs e precificação dinâmica avançada ficam fora da demo.

## 7. Roteiro de aceitação demonstrável

Clínica fictícia, serviços e histórico de demonstração identificados. Cliente autorizado envia "Limpeza de pele amanhã às 14h por R$ 150". Exemplo inicial: tabela R$180, insumos R$45, taxas e comissões 25%, margem mínima 25%. Oferta inicialmente viável. Aumentar custo para R$90; piso passa a R$180. A confirmação antiga deve ser recusada. Negociar R$180, confirmar e mostrar agenda. Simular ou confirmar pagamento no sandbox e marcar realização separadamente; verificar atualização de caixa e resultado sem digitação financeira. Mostrar a simulação de crédito baseada no histórico e explicar o plano de parceria, sem afirmar que um único agendamento gera aprovação.

Pitch: "As pequenas empresas vendem pelo WhatsApp, mas precisam reconstruir manualmente seus números. A Ópria transforma cada atendimento em gestão financeira, protege a margem de cada venda e cria uma base de dados capaz de, no futuro, viabilizar crédito produtivo por parceiros autorizados."
