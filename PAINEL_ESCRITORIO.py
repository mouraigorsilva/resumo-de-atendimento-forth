import streamlit as st
import pandas as pd
import plotly.express as px
from pathlib import Path
from datetime import datetime
import base64
import requests

st.set_page_config(page_title="FORTH REFRIGERAÇÃO - Painel Escritório", layout="wide", page_icon="❄️")

# --- FUNÇÃO DE SINCRONIZAÇÃO COM GITHUB ---
def salvar_no_github(caminho_local, caminho_no_repo, mensagem_commit):
    """Envia ou atualiza um arquivo CSV diretamente no repositório do GitHub."""
    token = st.secrets.get("GITHUB_TOKEN")
    repo = st.secrets.get("GITHUB_REPO")
    if not token or not repo:
        return

    url = f"https://github.com{repo}/contents/{caminho_no_repo}"
    headers = {
        "Authorization": f"token {token}",
        "Accept": "application/vnd.github.v3+json"
    }


    sha = None
    resposta_get = requests.get(url, headers=headers)
    if resposta_get.status_code == 200:
        sha = resposta_get.json().get("sha")

    with open(caminho_local, "rb") as f:
        conteudo_base64 = base64.b64encode(f.read()).decode("utf-8")

    dados = {
        "message": mensagem_commit,
        "content": conteudo_base64
    }
    if sha:
        dados["sha"] = sha

    resposta_put = requests.put(url, json=dados, headers=headers)
    if resposta_put.status_code not in (200, 201):
        st.error(f"Erro ao salvar {caminho_no_repo} no GitHub: {resposta_put.json().get('message')}")

# --- TELA DE LOGIN DO ESCRITÓRIO ---
if "autenticado_escritorio" not in st.session_state:
    st.session_state["autenticado_escritorio"] = False

if not st.session_state["autenticado_escritorio"]:
    col_l, col_c, col_r = st.columns([1, 1.5, 1])
    with col_c:
        caminho_logo = Path(__file__).parent / "logo2.jpeg"
        if caminho_logo.exists():
            st.image(str(caminho_logo), width=220)
        st.title("🔒 Painel Gerencial - Escritório")
        senha = st.text_input("Digite a senha de acesso:", type="password")
        if st.button("Entrar", type="primary", use_container_width=True):
            if senha == "forth2026":
                st.session_state["autenticado_escritorio"] = True
                st.rerun()
            else:
                st.error("❌ Senha incorreta.")
    st.stop()

# --- CABEÇALHO DO PAINEL ---
col_topo1, col_topo2 = st.columns([4, 1])
with col_topo1:
    st.title("❄️ FORTH REFRIGERAÇÃO — Engenharia Gestão & Inteligência")
with col_topo2:
    if st.button("🚪 Sair", use_container_width=True):
        st.session_state["autenticado_escritorio"] = False
        st.rerun()

# --- CARREGAMENTO DOS DADOS COMPARTILHADOS ---
pasta_base = Path(__file__).parent
caminho_os = pasta_base / "resumo de atendimento.csv"
caminho_clientes = pasta_base / "clientes.csv"
caminho_equipamentos = pasta_base / "equipamentos.csv"
caminho_pecas = pasta_base / "pecas.csv"

colunas_os = [
    "O.S. NUMERO", "CLIENTE", "CONTATO", "DATA DE ABERTURA", "DATA DE ATENDIMENTO",
    "HORA DE ENTRADA", "HORA DE SAÍDA", "EQUIPAMENTO", "PROBLEMA", "PARECER TECNICO",
    "PECAS USADAS", "PECAS NECESSARIAS", "EQUIPAMENTO FUNCIONANDO?", "TECNICO", "FOTOS"
]

if caminho_os.exists():
    df_os = pd.read_csv(caminho_os, sep=";", encoding="utf-8-sig", dtype=str).fillna("")
    if not df_os.empty and "O.S. NUMERO" in df_os.columns:
        df_os["O.S. NUMERO"] = df_os["O.S. NUMERO"].astype(str).str.replace(r"\.0$", "", regex=True).str.strip()
else:
    df_os = pd.DataFrame(columns=colunas_os)

if caminho_clientes.exists():
    df_clientes = pd.read_csv(caminho_clientes, sep=";", encoding="utf-8-sig", dtype=str).fillna("")
    if "TIPO" not in df_clientes.columns:
        df_clientes["TIPO"] = "AVULSO"
    df_clientes["TIPO"] = df_clientes["TIPO"].replace("", "AVULSO")
else:
    df_clientes = pd.DataFrame(columns=["CLIENTE", "CONTATO", "TIPO"])

if caminho_equipamentos.exists():
    df_equipamentos = pd.read_csv(caminho_equipamentos, sep=";", encoding="utf-8-sig", dtype=str).fillna("")
else:
    df_equipamentos = pd.DataFrame(columns=["EQUIPAMENTO"])

if caminho_pecas.exists():
    df_pecas = pd.read_csv(caminho_pecas, sep=";", encoding="utf-8-sig", dtype=str).fillna("")
else:
    df_pecas = pd.DataFrame(columns=["PECA", "CATEGORIA"])

# Cruza Tipo de Cliente (Contrato x Avulso) e extrai Mês/Ano da Data de Atendimento
mapa_tipo = dict(zip(df_clientes["CLIENTE"], df_clientes["TIPO"]))
df_os["TIPO_CLIENTE"] = df_os["CLIENTE"].map(mapa_tipo).fillna("AVULSO")
df_os["DATA_DT"] = pd.to_datetime(df_os["DATA DE ATENDIMENTO"], format="%d/%m/%Y", errors="coerce")
df_os["MES_ANO"] = df_os["DATA_DT"].dt.strftime("%m/%Y").fillna("Sem Data")

# --- ABAS PRINCIPAIS DO ESCRITÓRIO ---
aba_dash, aba_pecas, aba_cadastros = st.tabs([
    "📊 Relatórios & Período",
    "🔩 Controle de Peças & Compras",
    "🗂️ Cadastros (Clientes / Eq. / Peças)"
])

# ==============================================================================
# ABA 1: RELATÓRIOS & FILTROS POR PERÍODO
# ==============================================================================
with aba_dash:
    st.subheader("🔍 Filtros Gerenciais")
    f1, f2, f3, f4 = st.columns(4)

    meses_disp = ["TODOS"] + sorted(df_os["MES_ANO"].unique().tolist(), reverse=True)
    sel_mes = f1.selectbox("Mês / Ano", meses_disp)

    tipos_disp = ["TODOS", "CONTRATO", "AVULSO"]
    sel_tipo = f2.selectbox("Modalidade", tipos_disp)

    clientes_disp = ["TODOS"] + sorted(df_os[df_os["CLIENTE"] != ""]["CLIENTE"].unique().tolist())
    sel_cliente = f3.selectbox("Cliente / Filial", clientes_disp)

    tecnicos_disp = ["TODOS"] + sorted(df_os[df_os["TECNICO"] != ""]["TECNICO"].unique().tolist())
    sel_tecnico = f4.selectbox("Técnico", tecnicos_disp)

    df_filtrado = df_os.copy()
    if sel_mes != "TODOS":
        df_filtrado = df_filtrado[df_filtrado["MES_ANO"] == sel_mes]
    if sel_tipo != "TODOS":
        df_filtrado = df_filtrado[df_filtrado["TIPO_CLIENTE"] == sel_tipo]
    if sel_cliente != "TODOS":
        df_filtrado = df_filtrado[df_filtrado["CLIENTE"] == sel_cliente]
    if sel_tecnico != "TODOS":
        df_filtrado = df_filtrado[df_filtrado["TECNICO"] == sel_tecnico]

    # Indicadores rápidos
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total de O.S. no Filtro", len(df_filtrado))
    m2.metric("Chamados Contrato", len(df_filtrado[df_filtrado["TIPO_CLIENTE"] == "CONTRATO"]))
    m3.metric("Chamados Avulsos", len(df_filtrado[df_filtrado["TIPO_CLIENTE"] == "AVULSO"]))
    pendencias = len(df_filtrado[df_filtrado["EQUIPAMENTO FUNCIONANDO?"].isin(["NÃO", "PARCIALMENTE"])])
    m4.metric("Eq. Parados / Parciais", pendencias)

    st.divider()

    if not df_filtrado.empty:
        g1, g2 = st.columns(2)
        with g1:
            rank_cli = (
                df_filtrado[df_filtrado["CLIENTE"] != ""]
                .groupby(["CLIENTE", "TIPO_CLIENTE"])
                .size()
                .reset_index(name="QTD")
                .sort_values(by="QTD", ascending=False)
            )
            fig_bar = px.bar(
                rank_cli, x="CLIENTE", y="QTD", color="TIPO_CLIENTE", text="QTD",
                title="Chamados por Cliente / Filial",
                color_discrete_map={"CONTRATO": "#1f77b4", "AVULSO": "#ff7f0e"}
            )
            fig_bar.update_traces(textposition="outside")
            fig_bar.update_layout(xaxis_tickangle=-35)
            st.plotly_chart(fig_bar, use_container_width=True)

        with g2:
            rank_tec = (
                df_filtrado[df_filtrado["TECNICO"] != ""]["TECNICO"]
                .value_counts()
                .reset_index()
            )
            rank_tec.columns = ["TECNICO", "QTD"]
            fig_tec = px.pie(rank_tec, names="TECNICO", values="QTD", title="Distribuição por Técnico", hole=0.35)
            fig_tec.update_traces(textinfo="percent+label+value")
            st.plotly_chart(fig_tec, use_container_width=True)

        st.subheader("📋 Detalhamento dos Atendimentos Filtrados")
        colunas_exibir = [
            "O.S. NUMERO", "DATA DE ATENDIMENTO", "CLIENTE", "TIPO_CLIENTE",
            "EQUIPAMENTO", "EQUIPAMENTO FUNCIONANDO?", "TECNICO", "PECAS USADAS", "PECAS NECESSARIAS"
        ]
        st.dataframe(df_filtrado[colunas_exibir].iloc[::-1], use_container_width=True, hide_index=True)
    else:
        st.info("Nenhum atendimento encontrado para os filtros selecionados.")

# ==============================================================================
# ABA 2: CONTROLE DE PEÇAS USADAS E NECESSÁRIAS (COMPRAS / ORÇAMENTOS)
# ==============================================================================
with aba_pecas:
    st.subheader("🛒 Peças Necessárias (Pendências para Orçamento / Compra)")
    df_nec = df_os[df_os["PECAS NECESSARIAS"].str.strip() != ""][
        ["O.S. NUMERO", "DATA DE ATENDIMENTO", "CLIENTE", "TIPO_CLIENTE", "EQUIPAMENTO", "PECAS NECESSARIAS", "TECNICO"]
    ].iloc[::-1]

    if not df_nec.empty:
        st.dataframe(df_nec, use_container_width=True, hide_index=True)
    else:
        st.success("✅ Nenhuma pendência de peças necessárias registrada.")

    st.divider()

    st.subheader("🔧 Histórico de Peças Usadas em Campo")
    df_usadas = df_os[df_os["PECAS USADAS"].str.strip() != ""][
        ["O.S. NUMERO", "DATA DE ATENDIMENTO", "CLIENTE", "TIPO_CLIENTE", "EQUIPAMENTO", "PECAS USADAS", "TECNICO"]
    ].iloc[::-1]

    if not df_usadas.empty:
        st.dataframe(df_usadas, use_container_width=True, hide_index=True)
    else:
        st.info("Nenhuma peça usada registrada até o momento.")

# ==============================================================================
# ABA 3: GERENCIADOR DE CADASTROS (CLIENTES, EQUIPAMENTOS E CATÁLOGO DE PEÇAS)
# ==============================================================================
with aba_cadastros:
    c1, c2, c3 = st.columns(3)

    with c1:
        st.markdown("### 🏢 Clientes")
        df_cli_edit = st.data_editor(
            df_clientes,
            num_rows="dynamic",
            use_container_width=True,
            key="editor_clientes",
            column_config={
                "TIPO": st.column_config.SelectboxColumn("TIPO", options=["CONTRATO", "AVULSO"], required=True)
            }
        )
        if st.button("💾 Salvar Clientes", type="primary", use_container_width=True):
            df_cli_edit["CLIENTE"] = df_cli_edit["CLIENTE"].astype(str).str.strip().str.upper()
            df_cli_edit = df_cli_edit[df_cli_edit["CLIENTE"] != ""]
            df_cli_edit.to_csv(caminho_clientes, index=False, sep=";", encoding="utf-8-sig")
            salvar_no_github(caminho_clientes, "clientes.csv", "Atualiza cadastro de clientes pelo Painel Escritorio")
            st.success("Clientes salvos e sincronizados!")
            st.rerun()

    with c2:
        st.markdown("### ❄️ Equipamentos")
        df_eq_edit = st.data_editor(
            df_equipamentos,
            num_rows="dynamic",
            use_container_width=True,
            key="editor_equipamentos"
        )
        if st.button("💾 Salvar Equipamentos", type="primary", use_container_width=True):
            df_eq_edit["EQUIPAMENTO"] = df_eq_edit["EQUIPAMENTO"].astype(str).str.strip().str.upper()
            df_eq_edit = df_eq_edit[df_eq_edit["EQUIPAMENTO"] != ""]
            df_eq_edit.to_csv(caminho_equipamentos, index=False, sep=";", encoding="utf-8-sig")
            salvar_no_github(caminho_equipamentos, "equipamentos.csv", "Atualiza equipamentos pelo Painel Escritorio")
            st.success("Equipamentos salvos e sincronizados!")
            st.rerun()

    with c3:
        st.markdown("### 🔩 Catálogo de Peças")
        df_pecas_edit = st.data_editor(
            df_pecas,
            num_rows="dynamic",
            use_container_width=True,
            key="editor_pecas"
        )
        if st.button("💾 Salvar Peças", type="primary", use_container_width=True):
            df_pecas_edit["PECA"] = df_pecas_edit["PECA"].astype(str).str.strip().str.upper()
            df_pecas_edit = df_pecas_edit[df_pecas_edit["PECA"] != ""]
            df_pecas_edit.to_csv(caminho_pecas, index=False, sep=";", encoding="utf-8-sig")
            salvar_no_github(caminho_pecas, "pecas.csv", "Atualiza catalogo de pecas pelo Painel Escritorio")
            st.success("Catálogo de peças salvo no GitHub!")
            st.rerun()

