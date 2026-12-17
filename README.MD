# Sistema Multiagente — Processamento do Pedido P001

Projeto apresentado para a disciplina Desenvolvimento de Agentes Inteligentes.

## Problema

Uma loja precisa processar pedidos escritos em formulário ou linguagem natural sem inventar estoque, confirmar informações inexistentes ou executar uma reserva sem logística viável. O projeto combina sete componentes especializados — entrada, coordenação, estoque, logística, risco, negociação e revisão — que trocam pareceres e chegam a uma decisão verificável.

## Agentes

| Agente | Objetivo | Percepção | Decisão/Ação |
|---|---|---|---|
| Entrada por linguagem natural | Extrair dados estruturados | Texto livre | Usa Ollama quando disponível e parser determinístico como fallback |
| Coordenador | Orquestrar o fluxo | Pedido e pareceres | Valida entrada e determina o estado final |
| Estoque | Preservar o inventário | Item e quantidade | Verifica e reserva o estoque |
| Logística | Planejar entrega | Bairro e pedido | Calcula rota e ETA ou reporta falha |
| Risco | Avaliar viabilidade | Pedido e logística | Aprova ou rejeita com base em critérios de risco |
| Negociação | Ajustar condições | Propostas e limites | Negocia alterações ou aceita termos |
| Revisor | Autorizar o compromisso | Pareceres anteriores | Aprova ou mantém o pedido pendente |

## Arquitetura

```text
Texto estruturado ou linguagem natural
              ↓
        Extrator de dados
              ↓
Solicitante → Coordenador → Risco
                         → Estoque
                         → Logística
                         → Negociação
                         → Revisor
                         → Estado final
```

O estoque centraliza o estado mutável do inventário. O coordenador não considera uma leitura isolada como evidência suficiente; ele recolhe propostas e só confirma o pedido depois da aprovação do revisor.

Conceitos aplicados:

- agente e ambiente;
- estados e transições autorizadas;
- comunicação por mensagens;
- especialização de papéis;
- compromisso coletivo;
- alocação e recursos;
- conflito: estoque insuficiente;
- falha e replanejamento;
- rollback da reserva;
- auditoria por linha do tempo;
- critérios de parada e evidência;
- avaliação de risco;
- negociação e alternativas;
- entrada assistida por LLM com fallback determinístico;
- idempotência e persistência operacional.

## Fluxo

1. Receber pedido estruturado ou texto em linguagem natural.
2. Extrair item, quantidade e bairro.
3. Validar os campos obrigatórios.
4. Solicitar avaliação ao gestor de risco.
5. Se houver risco alto, gerar alternativas e manter o pedido pendente.
6. Verificar e reservar estoque.
7. Solicitar o cálculo da logística.
8. Reverter reservas após falha logística e gerar alternativas.
9. Enviar os pareceres ao revisor.
10. Confirmar com protocolo ou manter pendente.

Estados principais: `RECEIVED`, `CHECKING_STOCK`, `PLANNING_LOGISTICS`, `VALIDATING`, `COMMITTED`, `PENDING`, `FAILED`, `CANCELLED`.

## Executar

```powershell
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m streamlit run app.py
```

Abra o endereço exibido pelo Streamlit.

## Testes

```powershell
.venv\Scripts\python.exe -m pytest -q
```

Os testes cobrem pedido completo, quantidade inválida, estoque insuficiente, falha da logística, reversão e rastreabilidade dos eventos.

## Demonstração sugerida

1. Use entrada estruturada para processar P001 com 2 camisetas para o Centro.
2. Use linguagem natural com “Quero 12 camisetas para entregar no Norte” e mostre o alto risco.
3. Execute 2 tênis e demonstre o conflito por estoque insuficiente.
4. Ative a falha da logística e mostre a reversão da reserva.
5. Mostre alternativas geradas pelo negociador e a decisão do revisor.
6. Abra a linha do tempo e o histórico persistido.

## Tratamento de falhas

- Quantidade inválida: pedido fica pendente.
- Bairro ausente: pedido fica pendente.
- Estoque insuficiente: não chama logística nem confirma execução.
- Falha da logística: reverte qualquer reserva já criada.
- Falha do revisor: não autoriza o compromisso.
- Limite de ações não é ultrapassado pelo fluxo atual.

## Resultado esperado

A equipe demonstra vantagem ao separar responsabilidades, adicionar entrada por linguagem natural, avaliar risco, negociar alternativas e exigir evidência antes da confirmação. Ainda usa dados simulados e não representa um cluster distribuído, mas o comportamento é mais complexo, reproduzível e apresentável.

## Limitações e melhorias

- Integrar serviços externos de ERP/WMS e transportadoras.
- Substituir SQLite por um banco distribuído em produção.
- Implementar fila e processamento assíncrono.

## Defesa

A defesa será realizada nos dias 11 e 15.

## Uso operacional

Além da interface gráfica, o pedido pode ser processado pelo terminal:

```powershell
.venv\Scripts\python.exe -m src.cli --id P-001 --item camiseta --quantity 2 --neighborhood Centro
```

## Persistência

Os pedidos e o estoque ficam registrados em `data/orders.db`, usando SQLite. Isso permite:

- consultar histórico de pedidos;
- manter reservas entre reinícios;
- desfazer reservas após falhas;
- usar o mesmo núcleo pela interface ou pela linha de comando.

## Preparação para uso real

Antes de conectar o projeto a uma operação real, substitua o modo simulado por integrações verificáveis: API de ERP/WMS para estoque, API de transportadora para rotas, registro externo de pedidos e autenticação por usuário.

## API REST

Inicie o serviço operacional:

```powershell
.venv\Scripts\python.exe -m uvicorn src.api:app --reload --port 8000
```

Documentação interativa: `http://localhost:8000/docs`

Endpoints principais:

- `POST /orders` — processa um pedido com idempotência por código.
- `GET /orders` — lista pedidos.
- `GET /orders/{order_id}` — consulta um pedido.
- `POST /orders/{order_id}/cancel` — cancela e devolve estoque confirmado.
- `GET /inventory` — consulta o estoque.
- `PUT /inventory/{item}` — ajusta uma quantidade.

## Perguntas para a defesa

### 1. Qual problema o sistema resolve?

Ele evita confirmar pedidos sem estoque suficiente, sem entrega viável ou sem validação adequada, gerando uma decisão rastreável e auditável.

### 2. Por que ele é considerado um sistema multiagente?

Ele é multiagente porque sete componentes especializados percebem dados, produzem pareceres e colaboram sob coordenação para decidir o resultado de um pedido.

### 3. Quem são os agentes e quais são seus objetivos?

A entrada extrai dados, o coordenador orquestra o fluxo, o estoque garante recursos, a logística planeja a entrega, o gestor de risco avalia exceções, o negociador sugere alternativas e o revisor autoriza o compromisso.

### 4. Como os agentes percebem, decidem e agem?

Os agentes recebem objetos `Message`, avaliam seus dados e retornam um `Proposal` que pode reservar estoque, calcular rota, indicar risco, sugerir alternativas ou autorizar a execução.

### 5. Qual é a arquitetura do sistema?

A arquitetura é hierárquica: o extrator transforma entrada em dados, o coordenador consulta os componentes especializados, os pareceres chegam ao revisor e o estado final é persistido em SQLite.

### 6. Como os agentes interagem entre si?

Eles interagem por mensagens internas, pareceres e armazenamento compartilhado, mantendo o coordenador responsável por reunir evidências e decidir a próxima etapa.

### 7. Como as decisões são tomadas?

As decisões usam regras verificáveis sobre quantidade, bairro, estoque, logística e risco, enquanto a LLM ajuda apenas a interpretar texto e nunca substitui as validações determinísticas.

### 8. Como as tarefas e os recursos são distribuídos?

O coordenador distribui responsabilidades por especialização, o estoque controla reservas, a logística calcula entrega, o risco avalia exceções e o revisor combina os resultados sem alterar recursos diretamente.

### 9. Como conflitos são tratados, quando existem?

Conflitos de estoque, risco ou logística deixam o pedido pendente, geram uma alternativa pelo negociador e registram o motivo, revertendo reservas caso uma falha ocorra depois da reserva.

### 10. O que acontece quando algum componente falha?

Dados inválidos ficam pendentes, Ollama indisponível usa o parser determinístico, estoque ou logística insuficientes bloqueiam a confirmação, e a reserva é revertida quando necessário.

### 11. Quais conceitos estudados foram aplicados?

Foram aplicados agentes, ambientes, percepção, decisão, ação, estados, workflow, especialização, comunicação, compromisso, recursos, conflitos, falhas, rollback, autoridade, auditoria, risco, negociação e parada verificável.

### 12. Onde esses conceitos aparecem na implementação?

Eles aparecem em `src/models.py` e `src/agents.py` nos estados e decisões, em `src/intelligence.py` na interpretação, em `src/storage.py` na persistência e auditoria, e em `app.py`, `src/cli.py`, `src/api.py` e `tests/test_simulation.py` nas interfaces e validações.

### 13. Como o funcionamento do sistema foi testado?

Doze testes com banco temporário cobrem confirmação, dados inválidos, estoque, logística, rollback, persistência, cancelamento, idempotência, risco, negociação, linguagem natural e rastreabilidade, além de demonstrações pela interface, CLI e API.

### 14. Quais resultados demonstram vantagens ou desvantagens da solução?

A solução demonstra vantagem por separar responsabilidades, preservar estado, impedir duplicação, registrar ações e oferecer interfaces comuns, mas ainda usa dados simulados, SQLite local e integrações reais inexistentes.

### 15. Quais são as limitações e possíveis melhorias?

As limitações são o estoque localizado, falhas simuladas e ausência de autenticação, integrações reais e processamento distribuído, que poderiam ser resolvidos com ERP/WMS, transportadora, PostgreSQL, fila assíncrona e autenticação.

## Objetivo e requisitos do projeto

O objetivo é construir uma simulação apresentada de sistema multiagente que explique os conceitos da disciplina. O projeto atende ao requisito mínimo de pelo menos três agentes interagindo entre si e possui interface gráfica, API, CLI, testes e documentação para apresentação.