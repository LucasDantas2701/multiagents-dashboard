import uuid

import streamlit as st

from src.agents import CoordinatorAgent, StateStore
from src.models import Order
from src.intelligence import LanguageIntake


st.set_page_config(page_title="Operações Multiagente", page_icon="📦", layout="wide")

st.markdown("""
<style>
:root {
    --brand: #5b5ce2;
    --brand-2: #7c4dff;
    --surface: rgba(255, 255, 255, 0.92);
    --border: #e8eaf2;
    --text: #202230;
    --muted: #71758a;
}

.stApp {
    background:
        radial-gradient(circle at 10% 0%, rgba(123, 97, 255, 0.11), transparent 28%),
        radial-gradient(circle at 95% 10%, rgba(44, 195, 255, 0.10), transparent 22%),
        #f5f6fa;
}

[data-testid="stHeader"] { background: transparent; }
#MainMenu, footer { visibility: hidden; }

.block-container {
    max-width: 1180px;
    padding-top: 2.2rem;
    padding-bottom: 3rem;
}

h1, h2, h3 {
    color: var(--text);
    letter-spacing: -0.03em;
}

.hero {
    margin-bottom: 1.25rem;
    padding: 1.35rem 1.45rem;
    border: 1px solid rgba(91, 92, 226, 0.12);
    border-radius: 22px;
    background: linear-gradient(135deg, rgba(91,92,226,0.12), rgba(124,77,255,0.05));
}

.hero h1 {
    margin: 0;
    font-size: 2.25rem;
}

.hero p {
    margin: 0.35rem 0 0;
    color: var(--muted);
}

[data-testid="stMetric"] {
    padding: 1rem 1.1rem;
    border: 1px solid var(--border);
    border-radius: 18px;
    background: var(--surface);
    box-shadow: 0 8px 28px rgba(35, 38, 62, 0.055);
}

[data-testid="stMetricLabel"] { color: var(--muted); }
[data-testid="stMetricValue"] { color: var(--text); }

[data-testid="stForm"] {
    border: 1px solid var(--border);
    border-radius: 20px;
}

[data-testid="stDataFrame"] {
    border: 1px solid var(--border);
    border-radius: 16px;
    overflow: hidden;
    background: white;
}

[data-testid="stExpander"] {
    border: 1px solid var(--border) !important;
    border-radius: 14px !important;
    background: white;
}

div.stButton > button,
div[data-testid="stFormSubmitButton"] > button {
    border: 0;
    border-radius: 12px;
    min-height: 46px;
    background: linear-gradient(135deg, var(--brand), var(--brand-2));
    color: white;
    font-weight: 700;
    box-shadow: 0 10px 22px rgba(91, 92, 226, 0.20);
}

div.stButton > button:hover,
div[data-testid="stFormSubmitButton"] > button:hover {
    color: white;
    border: 0;
    transform: translateY(-1px);
}

[data-baseweb="select"] > div,
[data-baseweb="input"] > div,
[data-baseweb="textarea"] > div {
    border-radius: 12px !important;
    background: white;
}

.status-card {
    padding: 1.15rem;
    border: 1px solid var(--border);
    border-radius: 18px;
    background: white;
    box-shadow: 0 8px 28px rgba(35, 38, 62, 0.055);
}

.stock-card {
    margin-bottom: 0.55rem;
    padding: 0.85rem 1rem;
    border: 1px solid var(--border);
    border-radius: 14px;
    background: white;
}

hr { border-color: var(--border); }
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="hero">
    <h1>Central de Pedidos</h1>
    <p>Equipe multiagente para estoque, logística e autorização</p>
</div>
""", unsafe_allow_html=True)

store = StateStore()

inventory = store.database.inventory()
col1, col2, col3 = st.columns(3)
col1.metric("Agentes ativos", "7")
col2.metric("Itens monitorados", len(inventory))
col3.metric("Pedidos registrados", len(store.database.orders()))

left, right = st.columns([1, 1.25])

with left:
    with st.container(border=True):
        st.subheader("Novo pedido")
        default_id = f"P-{uuid.uuid4().hex[:6].upper()}"
        order_id = st.text_input("Código do pedido", value=default_id)

        input_mode = st.radio("Modo de entrada", ["Estruturado", "Linguagem natural"], horizontal=True)

        if input_mode == "Estruturado":
            item = st.selectbox("Item", [row["item"] for row in inventory])
            quantity = st.number_input("Quantidade", min_value=1, max_value=50, value=1)
            neighborhood = st.selectbox("Bairro", ["Centro", "Norte", "Sul", "Outro"])
        else:
            free_text = st.text_area(
                "Descreva o pedido",
                placeholder="Ex.: Quero 12 camisetas para entregar no Norte",
                height=100,
            )
            parsed = LanguageIntake().parse(free_text) if free_text.strip() else {"item": "", "quantity": 0, "neighborhood": ""}
            item = parsed["item"] or "camiseta"
            quantity = parsed["quantity"] or 1
            neighborhood = parsed["neighborhood"] or "Centro"
            st.caption(f"Interpretado: **{quantity} {item}(s)** para **{neighborhood}**")

        logistics_fail = st.toggle("Simular indisponibilidade da logística")

        if st.button("Processar pedido", type="primary", use_container_width=True):
            order = Order(order_id.strip(), item, int(quantity), neighborhood)
            result = CoordinatorAgent().run(order, store, logistics_fail)
            store.database.save_order(result)
            st.session_state["last_result"] = result

with right:
    with st.container(border=True):
        st.subheader("Estoque disponível")
        stock_columns = st.columns(3)
        for index, row in enumerate(store.database.inventory()):
            with stock_columns[index % 3]:
                st.markdown(
                    f'<div class="stock-card"><strong>{row["item"].capitalize()}</strong>'
                    f'<div style="font-size:1.7rem;font-weight:800;margin-top:.2rem">{row["quantity"]}</div>'
                    f'<small style="color:#71758a">unidades</small></div>',
                    unsafe_allow_html=True,
                )

st.divider()
result = st.session_state.get("last_result")
if result:
    col_status, col_reason = st.columns([1, 3])
    with col_status:
        if result.status == "COMMITTED":
            st.success(result.status)
            if result.protocol:
                st.code(result.protocol)
        else:
            st.warning(result.status)
    with col_reason:
        st.write(result.reason)

    timeline, proposals = st.columns([1.25, 1])
    with timeline:
        st.subheader("Linha do tempo")
        for event in result.events:
            icon = "✅" if event.result in ("aprovado", "válido", "concluído") else "⚠️"
            with st.expander(f"{event.step}. {icon} {event.agent} — {event.action}"):
                st.write(f"Resultado: **{event.result}**")
                st.json(event.data)

    with proposals:
        st.subheader("Pareceres dos agentes")
        for proposal in result.proposals:
            st.markdown(
                f"**{proposal.agent}:** {'aprovou' if proposal.approved else 'não aprovou'}  \n"
                f"_{proposal.reason}_"
            )

history_left, history_right = st.columns([3, 1])
with history_right:
    st.subheader("Operações")
    cancel_id = st.text_input("Cancelar pedido pelo código")
    if st.button("Cancelar pedido"):
        operation = store.database.cancel_order(cancel_id.strip())
        if operation["success"]:
            st.success(operation["reason"])
        else:
            st.error(operation["reason"])

    st.subheader("Ajustar estoque")
    stock_item = st.selectbox("Item para ajustar", [row["item"] for row in inventory], key="stock_item")
    stock_quantity = st.number_input("Nova quantidade", min_value=0, max_value=100000, value=8)
    if st.button("Salvar estoque"):
        store.database.adjust_stock(stock_item, int(stock_quantity))
        st.success("Estoque atualizado.")

with history_left:
    st.subheader("Histórico de pedidos")
    orders = store.database.orders()
    if orders:
        st.dataframe(orders, use_container_width=True, hide_index=True)
    else:
        st.info("Nenhum pedido processado ainda.")

with st.expander("Arquitetura do sistema"):
    st.graphviz_chart('''
digraph G {
  rankdir=LR;
  user [label="Solicitante"];
  coord [label="Coordenador", shape=box];
  stock [label="Estoque", shape=box];
  logistics [label="Logística", shape=box];
  reviewer [label="Revisor", shape=box];
  user -> coord;
  coord -> stock;
  coord -> logistics [label="se há estoque"];
  stock -> coord;
  logistics -> coord;
  coord -> reviewer;
  reviewer -> coord [label="autoriza/pendente"];
}
''')
