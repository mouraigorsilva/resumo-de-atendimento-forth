import streamlit as st
import pandas as pd
import plotly.express as px
from pathlib import Path
from fpdf import FPDF
from PIL import Image, ImageOps
import base64
import requests
import urllib.parse
from datetime import datetime, timedelta
from streamlit_drawable_canvas import st_canvas
import numpy as np
import streamlit.components.v1 as components


try:
    from pillow_heif import register_heif_opener
    register_heif_opener()
except ImportError:
    pass  # Continua funcionando normalmente com JPG, PNG e WEBP pelo Pillow padrão

st.set_page_config(page_title="FORTH REFRIGERAÇÃO", layout="wide")


def salvar_no_github(caminho_local, caminho_no_repo, mensagem_commit):
    """Envia ou atualiza um arquivo (CSV ou foto) diretamente no repositório do GitHub."""
    token = st.secrets.get("GITHUB_TOKEN")
    repo = st.secrets.get("GITHUB_REPO")
    if not token or not repo:
        return  # Se estiver rodando localmente sem secrets, ignora sem dar erro
        
    url = f"https://api.github.com/repos/{repo}/contents/{caminho_no_repo}"
    headers = {
        "Authorization": f"token {token}",
        "Accept": "application/vnd.github.v3+json"
    }

    # Verifica se o arquivo já existe no GitHub para pegar o SHA (necessário para atualizar)
    sha = None
    resposta_get = requests.get(url, headers=headers)
    if resposta_get.status_code == 200:
        sha = resposta_get.json().get("sha")

    # Lê o arquivo local e converte para Base64
    with open(caminho_local, "rb") as f:
        conteudo_base64 = base64.b64encode(f.read()).decode("utf-8")

    dados = {
        "message": mensagem_commit,
        "content": conteudo_base64
    }
    if sha:
        dados["sha"] = sha

    # Envia para o GitHub apenas UMA vez e avisa se houver erro
    resposta_put = requests.put(url, json=dados, headers=headers)
    if resposta_put.status_code not in (200, 201):
        st.error(f"Erro ao salvar {caminho_no_repo} no GitHub: {resposta_put.json().get('message')}")


def deletar_no_github(caminho_no_repo, mensagem_commit):
    """Remove um arquivo (como uma foto excluída) diretamente do repositório do GitHub."""
    token = st.secrets.get("GITHUB_TOKEN")
    repo = st.secrets.get("GITHUB_REPO")
    if not token or not repo:
        return

    url = f"https://api.github.com/repos/{repo}/contents/{caminho_no_repo}"
    headers = {
        "Authorization": f"token {token}",
        "Accept": "application/vnd.github.v3+json"
    }

    resposta_get = requests.get(url, headers=headers)
    if resposta_get.status_code == 200:
        sha = resposta_get.json().get("sha")
        dados = {
            "message": mensagem_commit,
            "sha": sha
        }
        requests.delete(url, json=dados, headers=headers)

def exibir_previa_pdf(pdf_bytes, titulo="👁️ Visualizar PDF na Tela (Prévia)", aberto=True, chave="pdf_previa"):
    """Exibe o PDF na tela usando st.pdf nativo ou iframe como alternativa."""
    with st.expander(titulo, expanded=aberto):
        if hasattr(st, "pdf"):
            st.pdf(pdf_bytes, key=chave)
        else:
            base64_pdf = base64.b64encode(pdf_bytes).decode("utf-8")
            pdf_display = f'<iframe src="data:application/pdf;base64,{base64_pdf}" width="100%" height="650" type="application/pdf"></iframe>'
            st.markdown(pdf_display, unsafe_allow_html=True)

def salvar_assinatura_canvas(canvas_result, caminho_destino):
    """Salva a assinatura do canvas em PNG transparente detectando os traços pretos."""
    try:
        if canvas_result is not None and canvas_result.image_data is not None:
            img_array = canvas_result.image_data.astype(np.uint8)
            # Verifica se há pixels escuros (traço da caneta) com opacidade
            tem_traco = np.any((img_array[:, :, 3] > 0) & (img_array[:, :, 0] < 200))
            if tem_traco:
                img_ass = Image.fromarray(img_array, mode="RGBA")
                # Torna o fundo cinza claro totalmente transparente caso tenha sido preenchido
                datas = img_ass.getdata()
                novos_dados = []
                for item in datas:
                    if item[0] > 200 and item[1] > 200 and item[2] > 200:
                        novos_dados.append((255, 255, 255, 0))
                    else:
                        novos_dados.append(item)
                img_ass.putdata(novos_dados)
                bbox = img_ass.getbbox()
                if bbox:
                    img_ass = img_ass.crop(bbox)
                img_ass.save(caminho_destino, format="PNG")
                return True
    except Exception as e:
        st.sidebar.warning(f"Aviso na assinatura: {e}")
    return False


def gerar_pdf_os(dados_os, pasta_fotos):

    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=False)  # Evita quebra automática indesejada

       # --- CABEÇALHO COM LOGO E DADOS DA EMPRESA ---
    caminho_logo = Path(__file__).parent / "logo2.jpeg"
    if caminho_logo.exists():
        pdf.image(str(caminho_logo), x=10, y=8, w=56)

    # Coluna Central: Título e Número da O.S. (entre X=68 e X=145)
    pdf.set_xy(68, 9)
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(77, 6, "FORTH REFRIGERAÇÃO", ln=True, align="C")

    pdf.set_x(68)
    pdf.set_font("Helvetica", "", 8)
    pdf.cell(77, 4, "Engenharia Mecânica e Refrigeração", ln=True, align="C")

    pdf.set_x(68)
    pdf.set_font("Helvetica", "", 8)
    pdf.cell(77, 4, "", ln=True, align="C")

    pdf.set_x(68)
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(77, 5, f"ORDEM DE SERVIÇO Nº {dados_os['O.S. NUMERO']}", ln=True, align="C")

   
    # Coluna Direita: Preenche a área em branco (X=146 até X=200)
    pdf.set_xy(146, 9)
    pdf.set_font("Helvetica", "B", 8)
    pdf.cell(54, 4, "CNPJ: 49.003.850/0001-32", ln=True, align="R")

    pdf.set_x(146)
    pdf.set_font("Helvetica", "", 8)
    pdf.cell(54, 4, "Tel/WhatsApp: (21) 4132-4213", ln=True, align="R")

    pdf.set_x(146)
    pdf.cell(54, 4, "forthrefrigeracao@gmail.com", ln=True, align="R")

    pdf.set_x(146)
    pdf.cell(54, 4, "Rua da Farinha, nº 215, Loja C", ln=True, align="R")
    
    pdf.set_x(146)
    pdf.cell(54, 4, "Penha Circular, Rio de Janeiro, RJ, 21011-040", ln=True, align="R")

    
    # Garante que a linha divisória fique sempre abaixo do logo (Y = 30)
    pdf.set_y(30)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(3)
    # --- FIM DO CABEÇALHO ---


       # --- CÁLCULO AUTOMÁTICO DO TEMPO DE PERMANÊNCIA ---
    tempo_permanencia = "Não informado"
    h_in_str = str(dados_os.get("HORA DE ENTRADA", "")).strip()
    h_out_str = str(dados_os.get("HORA DE SAÍDA", "")).strip()

    if h_in_str and h_out_str:
        try:
            t_in = datetime.strptime(h_in_str[:5], "%H:%M")
            t_out = datetime.strptime(h_out_str[:5], "%H:%M")
            diff = t_out - t_in
            # Se o atendimento virou a meia-noite (ex: 22:00 às 02:00)
            if diff.total_seconds() < 0:
                diff += timedelta(days=1)
            total_minutos = int(diff.total_seconds() // 60)
            horas, minutos = divmod(total_minutos, 60)
            tempo_permanencia = f"{horas:02d}h {minutos:02d}min"
        except Exception:
            tempo_permanencia = "-"

    # --- BUSCA CNPJ E ENDEREÇO NO CADASTRO DE CLIENTES (clientes.csv) ---
    cnpj_cli = str(dados_os.get("CNPJ", "")).strip()
    end_cli = str(dados_os.get("ENDERECO", dados_os.get("ENDEREÇO", ""))).strip()

    caminho_clientes = Path(__file__).parent / "clientes.csv"
    if (not cnpj_cli or not end_cli) and caminho_clientes.exists():
        try:
            df_cli_pdf = pd.read_csv(caminho_clientes, sep=None, engine="python", encoding="utf-8-sig").fillna("")
        except UnicodeDecodeError:
            df_cli_pdf = pd.read_csv(caminho_clientes, sep=None, engine="python", encoding="latin-1").fillna("")

        if "CLIENTE" in df_cli_pdf.columns:
            linha_cli = df_cli_pdf[df_cli_pdf["CLIENTE"].astype(str).str.strip() == str(dados_os["CLIENTE"]).strip()]
            if not linha_cli.empty:
                if not cnpj_cli and "CNPJ" in df_cli_pdf.columns:
                    cnpj_cli = str(linha_cli["CNPJ"].values[0]).strip()
                for col_end in ["ENDERECO", "ENDEREÇO", "LOGRADOURO"]:
                    if not end_cli and col_end in df_cli_pdf.columns:
                        end_cli = str(linha_cli[col_end].values[0]).strip()

    # --- CAMPOS DE TEXTO SIMPLES EM 2 COLUNAS ---
    hora_abertura_txt = str(dados_os.get("HORA DE ABERTURA", "")).strip()
    abertura_completa = f"{dados_os['DATA DE ABERTURA']}" + (f" às {hora_abertura_txt}" if hora_abertura_txt else "")

    linhas_duplas = [
        ("Cliente:", str(dados_os["CLIENTE"]), "CNPJ:", cnpj_cli or "Não informado"),
        ("Endereço:", end_cli or "Não informado", None, None),  # Ocupa a linha inteira para caber endereços longos
        ("Contato:", str(dados_os["CONTATO"]), "Técnico:", str(dados_os["TECNICO"])),
        ("Abertura:", abertura_completa, "Atendimento:", str(dados_os["DATA DE ATENDIMENTO"])),
        ("Horário:", f"{h_in_str} às {h_out_str}", "Permanência:", tempo_permanencia),
        ("Equipamento:", str(dados_os["EQUIPAMENTO"]), "Funcionando?:", str(dados_os["EQUIPAMENTO FUNCIONANDO?"])),
    ]

    for rot1, val1, rot2, val2 in linhas_duplas:
        if rot2 is None:
            # Linha inteira para o Endereço
            pdf.set_font("Helvetica", "B", 9.5)
            pdf.cell(28, 6, rot1, border=0)
            pdf.set_font("Helvetica", "", 9.5)
            pdf.cell(0, 6, val1, ln=True)
        else:
            # Coluna Esquerda (largura total 100mm)
            pdf.set_font("Helvetica", "B", 9.5)
            pdf.cell(28, 6, rot1, border=0)
            pdf.set_font("Helvetica", "", 9.5)
            pdf.cell(72, 6, val1[:36], border=0)

            # Coluna Direita (largura total 90mm)
            pdf.set_font("Helvetica", "B", 9.5)
            pdf.cell(28, 6, rot2, border=0)
            pdf.set_font("Helvetica", "", 9.5)
            pdf.cell(0, 6, val2, ln=True)

    pdf.ln(2)


    # Campos de texto longo (Relatórios)
    campos_longos = [
        ("PROBLEMA RELATADO", dados_os["PROBLEMA"]),
        ("PARECER TÉCNICO", dados_os["PARECER TECNICO"]),
        ("PEÇAS USADAS", dados_os["PECAS USADAS"]),
        ("PEÇAS NECESSÁRIAS", dados_os["PECAS NECESSARIAS"]),
    ]

    for titulo, texto in campos_longos:
        pdf.set_font("Helvetica", "B", 9)
        pdf.set_fill_color(230, 230, 230)
        pdf.cell(0, 6, f" {titulo}", ln=True, fill=True)
        pdf.set_font("Helvetica", "", 9)
        conteudo = str(texto) if str(texto).strip() else "Não informado."
        pdf.multi_cell(0, 5, conteudo, border=1)
        pdf.ln(2)

    # 1. PRIMEIRO: Bloco de Assinaturas fixo no final da 1ª página (Y = 278mm)
    pdf.set_y(278)
    y_assinatura = pdf.get_y()

    num_os_limpo = str(dados_os.get("O.S. NUMERO", "")).replace(".0", "").strip()
    caminho_ass_tec = Path(pasta_fotos) / f"OS_{num_os_limpo}_ass_tecnico.png"
    caminho_ass_cli = Path(pasta_fotos) / f"OS_{num_os_limpo}_ass_cliente.png"

    if caminho_ass_tec.exists():
        try:
            pdf.image(str(caminho_ass_tec), x=35, y=y_assinatura - 14, w=45, h=13, keep_aspect_ratio=True)
        except Exception:
            pass

    if caminho_ass_cli.exists():
        try:
            pdf.image(str(caminho_ass_cli), x=130, y=y_assinatura - 14, w=45, h=13, keep_aspect_ratio=True)
        except Exception:
            pass

    pdf.line(20, y_assinatura, 95, y_assinatura)
    pdf.line(115, y_assinatura, 190, y_assinatura)
    pdf.set_font("Helvetica", "", 8.5)
    pdf.cell(95, 5, "Assinatura do Técnico", align="C")
    pdf.cell(95, 5, "Assinatura do Cliente", align="C")

    # 2. POR ÚLTIMO: Abre uma 2ª página exclusiva para as Fotos Grandes (se existirem)
    fotos_str = str(dados_os.get("FOTOS", "")).strip()
    lista_fotos = [f.strip() for f in fotos_str.split(",") if f.strip() and f.strip().lower() != "nan"]
    caminhos_validos = [pasta_fotos / nome for nome in lista_fotos if (pasta_fotos / nome).exists()]

    if caminhos_validos:
        pdf.add_page()

        # Cabeçalho da 2ª página com logo e identificação da O.S.
        if caminho_logo.exists():
            pdf.image(str(caminho_logo), x=10, y=8, w=42)

        pdf.set_font("Helvetica", "B", 13)
        pdf.cell(0, 7, "FORTH REFRIGERAÇÃO", ln=True, align="C")
        pdf.set_font("Helvetica", "", 9.5)
        pdf.cell(0, 5, f"ANEXO FOTOGRÁFICO - O.S. Nº {dados_os['O.S. NUMERO']} ({dados_os['CLIENTE']})", ln=True, align="C")
        pdf.ln(4)

        pdf.line(10, pdf.get_y(), 200, pdf.get_y())
        pdf.ln(3)

        pdf.set_font("Helvetica", "B", 9.5)
        pdf.set_fill_color(230, 230, 230)
        pdf.cell(0, 6, " REGISTRO FOTOGRÁFICO DO ATENDIMENTO", ln=True, fill=True)
        pdf.ln(4)

        y_inicio_fotos = pdf.get_y()
        espaco_x = 8
        espaco_y = 6
        num_colunas = 2  # 2 colunas largas (~91 mm cada)

        total_fotos = len(caminhos_validos[:6])
        num_linhas = (total_fotos + 1) // 2

        largura_foto = (190 - espaco_x) / num_colunas
        altura_total_util = 282 - y_inicio_fotos
        altura_foto = min(115, (altura_total_util - (num_linhas - 1) * espaco_y) / num_linhas)

        for idx, caminho_img in enumerate(caminhos_validos[:6]):
            coluna = idx % num_colunas
            linha = idx // num_colunas

            pos_x = 10 + coluna * (largura_foto + espaco_x)
            pos_y = y_inicio_fotos + linha * (altura_foto + espaco_y)

            pdf.image(str(caminho_img), x=pos_x, y=pos_y, w=largura_foto, h=altura_foto, keep_aspect_ratio=True)

    return bytes(pdf.output())

# --- CAMINHOS DOS ARQUIVOS ---
caminho = Path(__file__).parent / "resumo de atendimento.csv"
caminho_clientes = Path(__file__).parent / "clientes.csv"
caminho_equipamentos = Path(__file__).parent / "equipamentos.csv"

# --- DADOS INICIAIS ---
dados_iniciais = [
    {"CLIENTE": "SPK EDEN", "CONTATO": ""},
    {"CLIENTE": "SPK SÃO MATEUS", "CONTATO": ""},
    {"CLIENTE": "SPK GUADALUPE", "CONTATO": ""},
    {"CLIENTE": "MTK ANCHIETA", "CONTATO": ""},
    {"CLIENTE": "MTK HIGIENÓPLIS", "CONTATO": ""},
    {"CLIENTE": "FRIGANSO SJM", "CONTATO": ""},
    {"CLIENTE": "FRIGANSO PENHA", "CONTATO": ""},
    {"CLIENTE": "SABOR TRADICIONAL", "CONTATO": ""},
    {"CLIENTE": "RANCHO PORTUGUÊS", "CONTATO": ""},
    {"CLIENTE": "LAR FABIANO DE CRISTO", "CONTATO": ""},
]

lista_base_equipamentos = [
    "ADEGAS", 
    "AR CONDICIONADO SPLIT PAREDE (HI-WALL)", 
    "AR CONDICIONADO SPLIT PISO TETO (SPACE)", 
    "AR CONDICIONADO SPLIT CASSETE", 
    "AR CONDICIONADO SPLIT DUTADO", 
    "AR CONDICIONADO CENTRAL (SELF)", 
    "AR CONDICIONADO DE JANELA (ACJ)",
    "AR CONDICIONADO PORTÁTIL (PINGUINO)", 
    "BALCÃO DO AÇOUGUE", 
    "BALCÃO DE LATICÍNEOS", 
    "BALCÃO DE IOGURTE", 
    "BALCÃO DE BANDEJA AUTO ATENDIMENTO", 
    "BALCÃO DE FLV", 
    "BALCÃO ILHA DE CONGELADOS", 
    "BALCÃO ILHA PLUG-IN", 
    "BALCÃO PLUG-IN DE COZINHA", 
    "BEBEDOURO SIMPLES", 
    "BEBEDOURO COMERCIAL 20 LITROS", 
    "BEBEDOURO COMERCIAL 50 LITROS", 
    "CAMARA DE CONGELAMENTO TÚNEL", 
    "CAMARA DE CONGELADOS",
    "CAMARA DE RESFRIADOS",
    "CAMARA DE RESFRIADOS PRESUNTARIA", 
    "CAMARA DE RESFRIADOS CARNE", 
    "CAMARA DE LATICÍNEOS", 
    "CAMARA DE SALGADOS", 
    "CAMARA DE PEIXES FRESCOS", 
    "CAMARA DE PEIXES CONGELADOS", 
    "CAMARA DE CARCAÇA BOVINA",
    "CAMARA DO AÇOUGUE", 
    "CAMARA DE CARCAÇA SUINA", 
    "CAMARA DE IMPRÓPRIOS", 
    "CAMARA DE LIXO", 
    "CAMARA DE FLV", 
    "CAMARA DE GELO", 
    "CAMARA DA PADARIA",
    "CAMARA DE OSSO",
    "CORREDOR TENDAL",
    "EXPEDIÇÃO",
    "CONDENSADOR REMOTO", 
    "UNIDADE CONDENSADORA", 
    "CONTAINER-REFRIGERADO", 
    "CHOPEIRAS", 
    "GELADEIRA COMERCIAL DUAS/QUATRO PORTAS DE INOX", 
    "GELADEIRA CLIMÁTICA PARA PÃO", 
    "SALA DE PREPARO DE ALIMENTOS", 
    "SALA DE DESOSSA",
    "SALA DE PORCIONADOS CARNES", 
    "SALA DE PORCIONADOS FRANGO",
    "SALA DE EMBALAGEM DE CARNE SECA",
    "SALGA",
    "VITRINE EXPOSITORA DE CONGELADOS", 
    "VITRINE EXPOSITORA DE BEBIDAS", 
    "TORTEIRAS GIRATÓRIAS"
]
equipamentos_iniciais = [{"EQUIPAMENTO": item} for item in lista_base_equipamentos]

colunas = [
    "O.S. NUMERO",
    "CLIENTE",
    "CONTATO",
    "DATA DE ABERTURA",
    "HORA DE ABERTURA",
    "DATA DE ATENDIMENTO",
    "HORA DE ENTRADA",
    "HORA DE SAÍDA",
    "EQUIPAMENTO",
    "PROBLEMA",
    "PARECER TECNICO",
    "PECAS USADAS",
    "PECAS NECESSARIAS",
    "EQUIPAMENTO FUNCIONANDO?",
    "TECNICO",
    "FOTOS"
]

if caminho.exists():
    resumo_de_atendimento = pd.read_csv(caminho, sep=";", encoding="utf-8-sig", dtype=str).fillna("")
else:
    resumo_de_atendimento = pd.DataFrame(columns=colunas)

# Garante que todas as colunas oficiais (incluindo HORA DE ABERTURA) existam mesmo em CSVs antigos
for col in colunas:
    if col not in resumo_de_atendimento.columns:
        resumo_de_atendimento[col] = ""
resumo_de_atendimento = resumo_de_atendimento[colunas]


# --- INÍCIO DA BARRA LATERAL ---
st.sidebar.write("# FORTH REFRIGERAÇÃO")
st.sidebar.write("### RESUMO DE ATENDIMENTO")

if "reset_form" not in st.session_state:
    st.session_state["reset_form"] = 0

rf = st.session_state["reset_form"]
# Lê parâmetros da URL apenas no carregamento inicial (antes de clicar em Limpar Formulário)
params = st.query_params if rf == 0 else {}
os_url = params.get("os", "")
cli_url = params.get("cli", "")
cont_url = params.get("cont", "")
data_ab_url = params.get("dab", "")
hora_ab_url = params.get("hab", "")
eq_url = params.get("eq", "")
prob_url = params.get("prob", "")
# Define a hora de abertura nos bastidores (usa a do link ou o horário atual de Brasília/RJ)
hora_abertura = hora_ab_url if hora_ab_url else (datetime.utcnow() - timedelta(hours=3)).strftime("%H:%M")

# 1. NÚMERO DA O.S. (AGORA NO TOPO, ANTES DO CLIENTE)
if not resumo_de_atendimento.empty and "O.S. NUMERO" in resumo_de_atendimento.columns:
    numeros_salvos = pd.to_numeric(resumo_de_atendimento["O.S. NUMERO"], errors="coerce").dropna()
    proximo_numero = int(numeros_salvos.max()) + 1 if not numeros_salvos.empty else 1
else:
    proximo_numero = 1

valor_inicial_os = int(os_url) if str(os_url).isdigit() else proximo_numero

numero = st.sidebar.number_input(
    "NÚMERO DA O.S. (Automático)",
    min_value=1,
    value=valor_inicial_os,
    step=1,
    key=f"num_os_{rf}"
)

# 2. CLIENTES
if caminho_clientes.exists():
    df_clientes = pd.read_csv(caminho_clientes, sep=";", encoding="utf-8-sig").fillna("")
else:
    df_clientes = pd.DataFrame(clientes_iniciais)
    df_clientes.to_csv(caminho_clientes, index=False, sep=";", encoding="utf-8-sig")

lista_clientes = sorted(df_clientes["CLIENTE"].unique().tolist())
opcoes_cli = [""] + lista_clientes
idx_cli_inicial = opcoes_cli.index(cli_url) if cli_url in opcoes_cli else 0

cliente = st.sidebar.selectbox("CLIENTE", opcoes_cli, index=idx_cli_inicial, key=f"cliente_{rf}")

# Busca o contato cadastrado no CSV para comparação
contato_atual = ""
if cliente:
    filtro = df_clientes.loc[df_clientes["CLIENTE"] == cliente, "CONTATO"]
    if not filtro.empty:
        contato_atual = str(filtro.values[0])

# Só preenche o campo CONTATO quando o usuário trocar de cliente (ou vier no link inicial)
chave_rastreador = f"cliente_anterior_{rf}"
if chave_rastreador not in st.session_state or st.session_state[chave_rastreador] != cliente:
    st.session_state[chave_rastreador] = cliente
    if rf == 0 and cont_url and cliente == cli_url:
        st.session_state[f"contato_{rf}"] = cont_url
    else:
        st.session_state[f"contato_{rf}"] = contato_atual

contato = st.sidebar.text_input("CONTATO", placeholder="Nome / Telefone", key=f"contato_{rf}")


# 3. DATAS E HORAS
agora_rj = datetime.utcnow() - timedelta(hours=3)
data_abertura = agora_rj.date()
if data_ab_url:
    try:
        data_abertura = datetime.strptime(data_ab_url, "%Y-%m-%d").date()
    except ValueError:
        pass

hora_abertura = hora_ab_url if hora_ab_url else agora_rj.strftime("%H:%M")

data_atendimento = st.sidebar.date_input("DATA DE ATENDIMENTO", format="DD/MM/YYYY", key=f"dat_{rf}")
hora_entrada = st.sidebar.time_input("HORA DE ENTRADA", value="now", key=f"hin_{rf}")
hora_saida = st.sidebar.time_input("HORA DE SAÍDA", value=None, key=f"hout_{rf}")

# 3. EQUIPAMENTOS
if caminho_equipamentos.exists():
    df_equipamentos = pd.read_csv(caminho_equipamentos, sep=";", encoding="utf-8-sig").fillna("")
else:
    df_equipamentos = pd.DataFrame(equipamentos_iniciais)
    df_equipamentos.to_csv(caminho_equipamentos, index=False, sep=";", encoding="utf-8-sig")

lista_equipamentos = sorted(df_equipamentos["EQUIPAMENTO"].unique().tolist())
opcoes_eq = [""] + lista_equipamentos
idx_eq_inicial = opcoes_eq.index(eq_url) if eq_url in opcoes_eq else 0

equipamento = st.sidebar.selectbox("EQUIPAMENTO", opcoes_eq, index=idx_eq_inicial, key=f"eq_select_{rf}")

# 4. RESTANTE DOS CAMPOS TÉCNICOS
problema = st.sidebar.text_area("PROBLEMA", value=prob_url, key=f"prob_{rf}")
parecer_tecnico = st.sidebar.text_area("PARECER TÉCNICO", key=f"par_{rf}")
pecas_usadas = st.sidebar.text_area("PEÇAS USADAS", key=f"pu_{rf}")
pecas_necessarias = st.sidebar.text_area("PEÇAS NECESSÁRIAS", key=f"pn_{rf}")
funcionando = st.sidebar.selectbox("EQUIPAMENTO FUNCIONANDO?", ["SIM", "NÃO", "PARCIALMENTE"], key=f"func_{rf}")
tecnico_responsavel = st.sidebar.selectbox("TÉCNICO RESPONSÁVEL", ["", "ALEXANDRE", "CAROLINA", "IGOR", "MOISÉS", "WALLACE"], key=f"tec_{rf}")

fotos = st.sidebar.file_uploader(
    "📁 FOTOS DO ATENDIMENTO (GALERIA)", 
    accept_multiple_files=True, 
    type=["png", "jpg", "jpeg", "webp"],
    key=f"gal_{rf}"
)

foto_camera = st.sidebar.camera_input("📸 TIRAR FOTO NA HORA (CELULAR)", key=f"cam_{rf}")

# --- QUADROS DE ASSINATURA DIGITAL ---
st.sidebar.markdown("---")
st.sidebar.markdown("### ✍️ Assinatura do Cliente")
st.sidebar.caption("Assine com o dedo no quadro cinza abaixo:")
with st.sidebar:
    canvas_cliente = st_canvas(
        fill_color="rgba(255, 255, 255, 0)",
        stroke_width=3,
        stroke_color="#000000",
        background_color="#EAECEF",
        height=120,
        width=250,
        drawing_mode="freedraw",
        update_streamlit=True,
        return_image_data=True,
        key=f"canvas_cli_{rf}"
    )

st.sidebar.markdown("### ✍️ Assinatura do Técnico")
st.sidebar.caption("Assine com o dedo no quadro cinza abaixo:")
with st.sidebar:
    canvas_tecnico = st_canvas(
        fill_color="rgba(255, 255, 255, 0)",
        stroke_width=3,
        stroke_color="#000000",
        background_color="#EAECEF",
        height=120,
        width=250,
        drawing_mode="freedraw",
        update_streamlit=True,
        return_image_data=True,
        key=f"canvas_tec_{rf}"
    )

# --- BOTÃO PARA SALVAR ATENDIMENTO ---
if st.sidebar.button("💾 Salvar Atendimento", type="primary", use_container_width=True):
    if not cliente or not equipamento:
        st.sidebar.error("⚠️ Preencha pelo menos o Cliente e o Equipamento!")
    else:
        # 1. Salva as fotos em uma pasta "fotos_os"
        pasta_fotos = Path(__file__).parent / "fotos_os"
        pasta_fotos.mkdir(exist_ok=True)

        # Junta TODAS as fotos da galeria + a foto tirada na hora (se houver)
        lista_arquivos = list(fotos) if fotos else []
        if foto_camera is not None:
            lista_arquivos.append(foto_camera)

        nomes_fotos = []
        houve_erro_foto = False

        for idx, foto in enumerate(lista_arquivos, start=1):
            try:
                nome_arquivo = f"OS_{int(numero)}_foto{idx}.jpg"
                caminho_foto = pasta_fotos / nome_arquivo

                foto.seek(0)
                img = Image.open(foto)
                img = ImageOps.exif_transpose(img)

                if img.mode != "RGB":
                    img = img.convert("RGB")

                img.thumbnail((1200, 1200))
                img.save(caminho_foto, format="JPEG", quality=85)

                salvar_no_github(caminho_foto, f"fotos_os/{nome_arquivo}", f"Adiciona foto {nome_arquivo}")
                nomes_fotos.append(nome_arquivo)

            except Exception as erro:
                houve_erro_foto = True
                st.sidebar.error(f"Erro na foto {idx}: {erro}")

        # 1.1 Salva as assinaturas (Cliente e Técnico) se tiverem sido preenchidas
        nome_ass_cli = f"OS_{int(numero)}_ass_cliente.png"
        caminho_ass_cli = pasta_fotos / nome_ass_cli
        if salvar_assinatura_canvas(canvas_cliente, caminho_ass_cli):
            salvar_no_github(caminho_ass_cli, f"fotos_os/{nome_ass_cli}", f"Assinatura cliente OS {int(numero)}")

        nome_ass_tec = f"OS_{int(numero)}_ass_tecnico.png"
        caminho_ass_tec = pasta_fotos / nome_ass_tec
        if salvar_assinatura_canvas(canvas_tecnico, caminho_ass_tec):
            salvar_no_github(caminho_ass_tec, f"fotos_os/{nome_ass_tec}", f"Assinatura tecnico OS {int(numero)}")

               # 2. Monta a nova linha de dados
        nova_os = pd.DataFrame([{
            "O.S. NUMERO": str(int(numero)),
            "CLIENTE": cliente,
            "CONTATO": contato,
            "DATA DE ABERTURA": data_abertura.strftime("%d/%m/%Y"),
            "HORA DE ABERTURA": hora_abertura,
            "DATA DE ATENDIMENTO": data_atendimento.strftime("%d/%m/%Y"),
            "HORA DE ENTRADA": hora_entrada.strftime("%H:%M") if hora_entrada else "",
            "HORA DE SAÍDA": hora_saida.strftime("%H:%M") if hora_saida else "",
            "EQUIPAMENTO": equipamento,
            "PROBLEMA": problema,
            "PARECER TECNICO": parecer_tecnico,
            "PECAS USADAS": pecas_usadas,
            "PECAS NECESSARIAS": pecas_necessarias,
            "EQUIPAMENTO FUNCIONANDO?": funcionando,
            "TECNICO": tecnico_responsavel,
            "FOTOS": ", ".join(nomes_fotos)
        }])


        # 3. Re-lê o CSV atual antes de salvar para nunca perder registros anteriores
        if caminho.exists():
            df_atual = pd.read_csv(caminho, sep=";", encoding="utf-8-sig", dtype=str).fillna("")
        else:
            df_atual = pd.DataFrame(columns=colunas)

        resumo_de_atendimento = pd.concat([df_atual, nova_os], ignore_index=True).fillna("")

        # Garante que todas as colunas oficiais existam e fiquem na ordem certa
        for col in colunas:
            if col not in resumo_de_atendimento.columns:
                resumo_de_atendimento[col] = ""
        resumo_de_atendimento = resumo_de_atendimento[colunas]

        resumo_de_atendimento.to_csv(caminho, index=False, sep=";", encoding="utf-8-sig")

        salvar_no_github(caminho, "resumo de atendimento.csv", f"Salva OS {int(numero)}")


        # 4. Confirma, guarda a última O.S. para baixar o PDF e mantém os dados na tela
        if not houve_erro_foto:
            st.session_state["ultima_os_salva"] = nova_os.iloc[0].to_dict()
            st.sidebar.success(f"✅ O.S. salva com {len(nomes_fotos)} foto(s)!")
            st.rerun()


# --- BOTÃO PARA LIMPAR FORMULÁRIO MANUALMENTE ---
if st.sidebar.button("🧹 Limpar Formulário", use_container_width=True):
    st.session_state["reset_form"] += 1
    st.session_state.qtd_equipamentos = 1
    if "ultima_os_salva" in st.session_state:
        del st.session_state["ultima_os_salva"]
    st.rerun()

# --- TELA PRINCIPAL ---
st.title("📋 Atendimento Técnico - Forth Refrigeração")

# 1. VISÃO DOS TÉCNICOS (Download e Prévia da O.S. recém-salva)
if "ultima_os_salva" in st.session_state:
    dados_recentes = st.session_state["ultima_os_salva"]
    pasta_fotos = Path(__file__).parent / "fotos_os"

    st.success(f"✅ Ordem de Serviço Nº {dados_recentes['O.S. NUMERO']} ({dados_recentes['CLIENTE']}) salva com sucesso!")
    pdf_bytes = gerar_pdf_os(dados_recentes, pasta_fotos)

    st.download_button(
        label="⬇️ Baixar PDF desta Ordem de Serviço",
        data=pdf_bytes,
        file_name=f"OS_{dados_recentes['O.S. NUMERO']}_{dados_recentes['CLIENTE']}.pdf",
        mime="application/pdf",
        type="primary"
    )

    exibir_previa_pdf(pdf_bytes, titulo="👁️ Visualizar PDF na Tela (Prévia)", aberto=True, chave="pdf_tecnico")
else:
    st.info("👈 Preencha os dados do atendimento na aba lateral para gerar a Ordem de Serviço.")

# 2. VISÃO DO ESCRITÓRIO (Protegida por senha)
with st.expander("🔒 Painel Gerencial - Acesso Restrito (Escritório)"):
    senha_digitada = st.text_input("Digite a senha de administrador:", type="password")

    # Troque "forth2026" pela senha que você desejar
    if senha_digitada == "forth2026":
        if resumo_de_atendimento.empty:
            st.info("Nenhum atendimento registrado ainda.")
        else:
            
                       
                       # --- 1. HISTÓRICO E EXPORTAÇÃO DE RELATÓRIOS ---
            with st.expander("📊 Histórico e Exportação de Relatórios", expanded=False):
                col_f1, col_f2, col_f3, col_f4 = st.columns(4)

                lista_clientes_filtro = ["TODOS"] + sorted({str(c).strip() for c in resumo_de_atendimento["CLIENTE"].dropna() if str(c).strip()})
                lista_tecnicos_filtro = ["TODOS"] + sorted({str(t).strip() for t in resumo_de_atendimento["TECNICO"].dropna() if str(t).strip()})

                cliente_filtro = col_f1.selectbox("Filtrar por Cliente:", lista_clientes_filtro)
                tecnico_filtro = col_f2.selectbox("Filtrar por Técnico:", lista_tecnicos_filtro)
                data_ini = col_f3.date_input("Data Inicial:", value=None, format="DD/MM/YYYY")
                data_fim = col_f4.date_input("Data Final:", value=None, format="DD/MM/YYYY")

                df_filtrado = resumo_de_atendimento.copy()

                # Filtro por Cliente
                if cliente_filtro != "TODOS":
                    df_filtrado = df_filtrado[df_filtrado["CLIENTE"] == cliente_filtro]

                # Filtro por Técnico
                if tecnico_filtro != "TODOS":
                    df_filtrado = df_filtrado[df_filtrado["TECNICO"] == tecnico_filtro]

                # Filtro por Período (Data de Atendimento)
                if data_ini or data_fim:
                    datas_convertidas = pd.to_datetime(df_filtrado["DATA DE ATENDIMENTO"], format="%d/%m/%Y", errors="coerce")
                    if data_ini:
                        df_filtrado = df_filtrado[datas_convertidas >= pd.to_datetime(data_ini)]
                    if data_fim:
                        df_filtrado = df_filtrado[datas_convertidas <= pd.to_datetime(data_fim)]

                st.caption("💡 Dê dois cliques em qualquer célula para editar ou selecione a caixa à esquerda da linha e aperte Delete para excluir.")

                # Tabela editável
                df_editado = st.data_editor(
                    df_filtrado,
                    num_rows="dynamic",
                    use_container_width=True,
                    key="editor_os"
                )

                # Botão para gravar as alterações no arquivo CSV
                if st.button("💾 Salvar Alterações / Exclusões na Tabela", type="primary"):
                    indices_filtrados = df_filtrado.index
                    resumo_sem_filtrados = resumo_de_atendimento.drop(index=indices_filtrados)
                    resumo_atualizado = pd.concat([resumo_sem_filtrados, df_editado], ignore_index=True)

                    # Reordena pelo número da O.S.
                    resumo_atualizado["ordem_temp"] = pd.to_numeric(resumo_atualizado["O.S. NUMERO"], errors="coerce")
                    resumo_atualizado = resumo_atualizado.sort_values("ordem_temp").drop(columns=["ordem_temp"])

                    # Garante texto vazio no lugar de None e salva localmente
                    resumo_atualizado.fillna("").to_csv(caminho, index=False, sep=";", encoding="utf-8-sig")

                    # ---> ENVIA O CSV ATUALIZADO PARA O GITHUB <---
                    salvar_no_github(caminho, "resumo de atendimento.csv", "Atualiza/Exclui OS pelo painel")

                    st.success("✅ Alterações salvas com sucesso!")
                    st.rerun()

                # Botão para baixar a tabela filtrada (abre direto no Excel com acentos corretos)
                csv_export = df_filtrado.to_csv(index=False, sep=";", encoding="utf-8-sig").encode("utf-8-sig")
                nome_arquivo_relatorio = f"Relatorio_Forth_{cliente_filtro.replace(' ', '_')}.csv"

                st.download_button(
                    label="📥 Baixar Relatório Filtrado (Planilha Excel/CSV)",
                    data=csv_export,
                    file_name=nome_arquivo_relatorio,
                    mime="text/csv"
                )
            # --- 2. GERAR LINK DE CHAMADO PARA TÉCNICO (WHATSAPP) ---
            with st.expander("📲 Gerar Link de Chamado para Técnico (WhatsApp)", expanded=False):
                # Calcula o próximo número de O.S. disponível como sugestão
                if not resumo_de_atendimento.empty and "O.S. NUMERO" in resumo_de_atendimento.columns:
                    nums = pd.to_numeric(resumo_de_atendimento["O.S. NUMERO"], errors="coerce").dropna()
                    prox_os_link = int(nums.max()) + 1 if not nums.empty else 1
                else:
                    prox_os_link = 1

                col_l1, col_l2, col_l3 = st.columns([1, 2, 2])
                link_os = col_l1.number_input("Nº da O.S.", min_value=1, value=prox_os_link, step=1, key="link_os")
                link_cliente = col_l2.selectbox("Cliente do Chamado", [""] + lista_clientes, key="link_cli")

                # Busca contato automático ao escolher o cliente
                contato_sugerido = ""
                if link_cliente:
                    f_cont = df_clientes.loc[df_clientes["CLIENTE"] == link_cliente, "CONTATO"]
                    if not f_cont.empty:
                        contato_sugerido = str(f_cont.values[0])

                link_contato = col_l3.text_input("Contato", value=contato_sugerido, key=f"link_cont_{link_cliente}")

                col_l4, col_l5, col_l6 = st.columns([1, 1, 2])
                link_data_ab = col_l4.date_input("Data de Abertura", format="DD/MM/YYYY", key="link_dab")
                link_hora_ab = col_l5.time_input("Hora de Abertura", value="now", key="link_hab")
                link_equipamento = col_l6.selectbox("Equipamento", [""] + lista_equipamentos, key="link_eq")

                link_problema = st.text_area("Problema Relatado pelo Cliente", key="link_prob")

                url_base_app = "https://streamlit.app"

                parametros_url = {
                    "os": str(int(link_os)),
                    "cli": link_cliente,
                    "cont": link_contato,
                    "dab": link_data_ab.strftime("%Y-%m-%d"),
                    "hab": link_hora_ab.strftime("%H:%M") if link_hora_ab else "",
                    "eq": link_equipamento,
                    "prob": link_problema
                }
                parametros_limpos = {k: v for k, v in parametros_url.items() if v}
                query_string = urllib.parse.urlencode(parametros_limpos)
                link_final = f"{url_base_app}/?{query_string}"

                st.markdown("**🔗 Link pronto para enviar ao técnico (clique no ícone de copiar no canto direito):**")
                st.code(link_final, language="text")

           # --- 3. CADASTRO E EDIÇÃO DE EQUIPAMENTOS ---
            with st.expander("❄️ Cadastro e Edição de Equipamentos", expanded=False):
                tab_novo_eq, tab_edit_eq = st.tabs(["➕ Cadastrar Novo Equipamento", "✏️ Editar / Excluir Equipamento"])

                with tab_novo_eq:
                    c_eq1, c_eq2 = st.columns([3, 1])
                    novo_equipamento_adm = c_eq1.text_input(
                        "Nome do Novo Equipamento",
                        placeholder="Ex: CÂMARA FRIA CONGELADOS, SPLIT 30.000 BTUS...",
                        key="adm_novo_eq"
                    ).strip().upper()

                    c_eq2.write("")
                    c_eq2.write("")
                    if c_eq2.button("💾 Salvar Equipamento", type="primary", use_container_width=True, key="btn_adm_salvar_eq"):
                        if not novo_equipamento_adm:
                            st.warning("⚠️ Informe o nome do equipamento.")
                        elif novo_equipamento_adm in lista_equipamentos:
                            st.warning("⚠️ Este equipamento já está cadastrado.")
                        else:
                            nova_linha_eq = pd.DataFrame([{"EQUIPAMENTO": novo_equipamento_adm}])
                            df_equipamentos = pd.concat([df_equipamentos, nova_linha_eq], ignore_index=True)
                            df_equipamentos.fillna("").to_csv(caminho_equipamentos, index=False, sep=";", encoding="utf-8-sig")
                            salvar_no_github(caminho_equipamentos, "equipamentos.csv", f"Cadastra equipamento {novo_equipamento_adm}")
                            st.success(f"✅ Equipamento **{novo_equipamento_adm}** cadastrado!")
                            st.rerun()

                with tab_edit_eq:
                    eq_editar_sel = st.selectbox("Selecione o equipamento:", [""] + lista_equipamentos, key="adm_sel_edit_eq")
                    if eq_editar_sel:
                        ed_eq_nome = st.text_input("Corrigir Nome do Equipamento", value=eq_editar_sel, key=f"ed_nome_eq_{eq_editar_sel}").strip().upper()

                        c_beq1, c_beq2 = st.columns(2)
                        if c_beq1.button("💾 Salvar Alteração", type="primary", use_container_width=True, key="btn_adm_atualizar_eq"):
                            if not ed_eq_nome:
                                st.warning("⚠️ O nome não pode ficar vazio.")
                            elif ed_eq_nome != eq_editar_sel and ed_eq_nome in lista_equipamentos:
                                st.warning("⚠️ Já existe outro equipamento com esse nome.")
                            else:
                                df_equipamentos.loc[df_equipamentos["EQUIPAMENTO"] == eq_editar_sel, "EQUIPAMENTO"] = ed_eq_nome
                                df_equipamentos.fillna("").to_csv(caminho_equipamentos, index=False, sep=";", encoding="utf-8-sig")
                                salvar_no_github(caminho_equipamentos, "equipamentos.csv", f"Edita equipamento {eq_editar_sel} para {ed_eq_nome}")
                                st.success(f"✅ Equipamento atualizado para **{ed_eq_nome}**!")
                                st.rerun()

                        if c_beq2.button("🗑️ Excluir Equipamento", use_container_width=True, key="btn_adm_excluir_eq"):
                            df_equipamentos = df_equipamentos[df_equipamentos["EQUIPAMENTO"] != eq_editar_sel]
                            df_equipamentos.fillna("").to_csv(caminho_equipamentos, index=False, sep=";", encoding="utf-8-sig")
                            salvar_no_github(caminho_equipamentos, "equipamentos.csv", f"Exclui equipamento {eq_editar_sel}")
                            st.success(f"🗑️ Equipamento **{eq_editar_sel}** removido!")
                            st.rerun()
            # --- CADASTRO E EDIÇÃO DE PEÇAS DO CATÁLOGO ---
            with st.expander("🔩 Cadastro e Edição de Peças do Catálogo", expanded=False):
                caminho_pecas_adm = Path(__file__).parent / "pecas.csv"
                if caminho_pecas_adm.exists():
                    try:
                        df_pecas_adm = pd.read_csv(caminho_pecas_adm, sep=";", encoding="utf-8-sig").fillna("")
                    except Exception:
                        df_pecas_adm = pd.read_csv(caminho_pecas_adm, sep=None, engine="python", encoding="latin-1").fillna("")
                else:
                    df_pecas_adm = pd.DataFrame(columns=["PECA"])

                if len(df_pecas_adm.columns) == 0:
                    df_pecas_adm = pd.DataFrame(columns=["PECA"])
                col_nome_peca = df_pecas_adm.columns[0]

                lista_pecas_adm = sorted([
                    str(p).strip().upper()
                    for p in df_pecas_adm[col_nome_peca].unique().tolist()
                    if str(p).strip() and str(p).strip().upper() not in ("PECA", "PEÇA")
                ])

                tab_nova_p, tab_edit_p = st.tabs(["➕ Cadastrar Nova Peça", "✏️ Editar / Excluir Peça"])

                # --- ABA 1: CADASTRAR NOVA PEÇA ---
                with tab_nova_p:
                    c_np1, c_np2 = st.columns([3, 1])
                    nova_peca_adm = c_np1.text_input(
                        "Nome da Nova Peça",
                        placeholder="Ex: VÁLVULA DE EXPANSÃO DANFOSS, CONTATOR WEG CWM32...",
                        key="adm_nova_peca"
                    ).strip().upper()

                    c_np2.write("")
                    c_np2.write("")
                    if c_np2.button("💾 Salvar Peça", type="primary", use_container_width=True, key="btn_adm_salvar_peca"):
                        if not nova_peca_adm:
                            st.warning("⚠️ Informe o nome da peça.")
                        elif nova_peca_adm in lista_pecas_adm:
                            st.warning("⚠️ Esta peça já está cadastrada no catálogo.")
                        else:
                            nova_linha_p = pd.DataFrame([{col_nome_peca: nova_peca_adm}])
                            df_pecas_adm = pd.concat([df_pecas_adm, nova_linha_p], ignore_index=True)
                            df_pecas_adm.fillna("").to_csv(caminho_pecas_adm, index=False, sep=";", encoding="utf-8-sig")
                            salvar_no_github(caminho_pecas_adm, "pecas.csv", f"Cadastra peça {nova_peca_adm}")
                            st.success(f"✅ Peça **{nova_peca_adm}** cadastrada no catálogo!")
                            st.rerun()

                # --- ABA 2: EDITAR OU EXCLUIR PEÇA EXISTENTE ---
                with tab_edit_p:
                    peca_editar_sel = st.selectbox("Selecione a peça do catálogo:", [""] + lista_pecas_adm, key="adm_sel_edit_peca")
                    if peca_editar_sel:
                        ed_peca_nome = st.text_input(
                            "Corrigir Nome da Peça",
                            value=peca_editar_sel,
                            key=f"ed_nome_peca_{peca_editar_sel}"
                        ).strip().upper()

                        c_bp1, c_bp2 = st.columns(2)
                        if c_bp1.button("💾 Salvar Alteração", type="primary", use_container_width=True, key="btn_adm_atualizar_peca"):
                            if not ed_peca_nome:
                                st.warning("⚠️ O nome da peça não pode ficar vazio.")
                            elif ed_peca_nome != peca_editar_sel and ed_peca_nome in lista_pecas_adm:
                                st.warning("⚠️ Já existe outra peça com esse nome no catálogo.")
                            else:
                                df_pecas_adm.loc[df_pecas_adm[col_nome_peca].str.strip().str.upper() == peca_editar_sel, col_nome_peca] = ed_peca_nome
                                df_pecas_adm.fillna("").to_csv(caminho_pecas_adm, index=False, sep=";", encoding="utf-8-sig")
                                salvar_no_github(caminho_pecas_adm, "pecas.csv", f"Edita peça {peca_editar_sel} para {ed_peca_nome}")
                                st.success(f"✅ Peça atualizada para **{ed_peca_nome}**!")
                                st.rerun()

                        if c_bp2.button("🗑️ Excluir Peça", use_container_width=True, key="btn_adm_excluir_peca"):
                            df_pecas_adm = df_pecas_adm[df_pecas_adm[col_nome_peca].str.strip().str.upper() != peca_editar_sel]
                            df_pecas_adm.fillna("").to_csv(caminho_pecas_adm, index=False, sep=";", encoding="utf-8-sig")
                            salvar_no_github(caminho_pecas_adm, "pecas.csv", f"Exclui peça {peca_editar_sel}")
                            st.success(f"🗑️ Peça **{peca_editar_sel}** removida do catálogo!")
                            st.rerun()
            
                        # --- CADASTRO E EDIÇÃO DE CLIENTES (CNPJ E ENDEREÇO) ---
            with st.expander("🏢 Cadastro e Edição de Clientes (CNPJ e Endereço)", expanded=False):
                # Garante que as colunas novas existam no arquivo clientes.csv
                for col_obrigatoria in ["CLIENTE", "CONTATO", "CNPJ", "ENDERECO", "TIPO"]:
                    if col_obrigatoria not in df_clientes.columns:
                        df_clientes[col_obrigatoria] = "AVULSO" if col_obrigatoria == "TIPO" else ""

                tab_novo_cli, tab_edit_cli = st.tabs(["➕ Cadastrar Novo Cliente", "✏️ Editar Cliente Existente"])

                # --- ABA 1: CADASTRAR NOVO CLIENTE ---
                with tab_novo_cli:
                    c_nc1, c_nc2, c_nc3 = st.columns([2, 1.5, 1])
                    novo_cliente = c_nc1.text_input("Nome do Cliente / Filial", key="adm_novo_cli").strip().upper()
                    novo_contato = c_nc2.text_input("Contato (Nome / Telefone)", key="adm_novo_cont").strip()
                    novo_tipo = c_nc3.selectbox("Modalidade", ["AVULSO", "CONTRATO"], key="adm_novo_tipo")

                    c_nc4, c_nc5 = st.columns([1.2, 2.8])
                    novo_cnpj = c_nc4.text_input("CNPJ", placeholder="00.000.000/0001-00", key="adm_novo_cnpj").strip()
                    novo_end = c_nc5.text_input("Endereço Completo", placeholder="Rua, Número, Bairro, Cidade - UF", key="adm_novo_end").strip()

                    if st.button("💾 Salvar Novo Cliente", type="primary", key="btn_adm_salvar_cli"):
                        if not novo_cliente:
                            st.warning("⚠️ Informe o nome do cliente.")
                        elif novo_cliente in lista_clientes:
                            st.warning("⚠️ Este cliente já está cadastrado. Use a aba 'Editar Cliente Existente'.")
                        else:
                            nova_linha_cli = pd.DataFrame([{
                                "CLIENTE": novo_cliente,
                                "CONTATO": novo_contato,
                                "CNPJ": novo_cnpj,
                                "ENDERECO": novo_end,
                                "TIPO": novo_tipo
                            }])
                            df_clientes = pd.concat([df_clientes, nova_linha_cli], ignore_index=True)
                            df_clientes.fillna("").to_csv(caminho_clientes, index=False, sep=";", encoding="utf-8-sig")
                            salvar_no_github(caminho_clientes, "clientes.csv", f"Cadastra cliente {novo_cliente}")
                            st.success(f"✅ Cliente **{novo_cliente}** cadastrado com sucesso!")
                            st.rerun()

                # --- ABA 2: EDITAR CLIENTE EXISTENTE ---
                with tab_edit_cli:
                    cli_editar_sel = st.selectbox("Selecione o cliente para editar:", [""] + lista_clientes, key="adm_sel_edit_cli")
                    if cli_editar_sel:
                        idx_cli = df_clientes[df_clientes["CLIENTE"] == cli_editar_sel].index[0]
                        dados_cli_atual = df_clientes.loc[idx_cli].fillna("")

                        c_ec1, c_ec2, c_ec3 = st.columns([2, 1.5, 1])
                        ed_cli_nome = c_ec1.text_input("Nome do Cliente", value=str(dados_cli_atual["CLIENTE"]), key=f"ed_nome_{cli_editar_sel}").strip().upper()
                        ed_cli_cont = c_ec2.text_input("Contato", value=str(dados_cli_atual["CONTATO"]), key=f"ed_cont_{cli_editar_sel}").strip()

                        tipos_cli = ["AVULSO", "CONTRATO"]
                        idx_tipo_c = tipos_cli.index(str(dados_cli_atual["TIPO"])) if str(dados_cli_atual["TIPO"]) in tipos_cli else 0
                        ed_cli_tipo = c_ec3.selectbox("Modalidade", tipos_cli, index=idx_tipo_c, key=f"ed_tipo_{cli_editar_sel}")

                        c_ec4, c_ec5 = st.columns([1.2, 2.8])
                        ed_cli_cnpj = c_ec4.text_input("CNPJ", value=str(dados_cli_atual["CNPJ"]), key=f"ed_cnpj_{cli_editar_sel}").strip()
                        ed_cli_end = c_ec5.text_input("Endereço Completo", value=str(dados_cli_atual["ENDERECO"]), key=f"ed_end_{cli_editar_sel}").strip()

                        if st.button("💾 Atualizar Cadastro do Cliente", type="primary", key="btn_adm_atualizar_cli"):
                            df_clientes.loc[idx_cli, "CLIENTE"] = ed_cli_nome
                            df_clientes.loc[idx_cli, "CONTATO"] = ed_cli_cont
                            df_clientes.loc[idx_cli, "CNPJ"] = ed_cli_cnpj
                            df_clientes.loc[idx_cli, "ENDERECO"] = ed_cli_end
                            df_clientes.loc[idx_cli, "TIPO"] = ed_cli_tipo

                            df_clientes.fillna("").to_csv(caminho_clientes, index=False, sep=";", encoding="utf-8-sig")
                            salvar_no_github(caminho_clientes, "clientes.csv", f"Atualiza cadastro de {ed_cli_nome}")
                            st.success(f"✅ Cadastro de **{ed_cli_nome}** atualizado com sucesso!")
                            st.rerun()


            # --- EDITOR DE ORDEM DE SERVIÇO ---
            with st.expander("📋 Editor de Ordem de Serviço", expanded=False):
                # Inverte a tabela para mostrar sempre a última O.S. primeiro (estilo e-mail)
                df_os_recentes = resumo_de_atendimento.iloc[::-1]

                opcoes_os = [
                    f"O.S. {row['O.S. NUMERO']} - {row['CLIENTE']} ({row['DATA DE ATENDIMENTO']})"
                    for _, row in df_os_recentes.iterrows()
                ]

                os_para_editar = st.selectbox(
                    "Selecione a O.S. para editar, anexar fotos ou baixar PDF:",
                    opcoes_os,
                    key="select_editar_os"
                )

                if os_para_editar:
                    pos_lista = opcoes_os.index(os_para_editar)
                    idx_ed = df_os_recentes.index[pos_lista]
                    dados_ed = resumo_de_atendimento.loc[idx_ed].fillna("")
                    pasta_fotos = Path(__file__).parent / "fotos_os"
                    os_num_atual = dados_ed["O.S. NUMERO"]

                    # --- PARTE 1: DADOS GERAIS, PROBLEMA E PARECER TÉCNICO ---
                    col_e1, col_e2 = st.columns(2)
                    ed_cliente = col_e1.text_input("Cliente", value=str(dados_ed["CLIENTE"]), key=f"ed_cli_{os_num_atual}")
                    ed_contato = col_e2.text_input("Contato", value=str(dados_ed["CONTATO"]), key=f"ed_cont_{os_num_atual}")

                    col_e3, col_e4, col_e4b, col_e5 = st.columns([1, 1, 1, 2])
                    ed_data_ab = col_e3.text_input("Data Abertura", value=str(dados_ed.get("DATA DE ABERTURA", "")), key=f"ed_dab_{os_num_atual}")
                    ed_hora_ab = col_e4.text_input("Hora Abertura", value=str(dados_ed.get("HORA DE ABERTURA", "")), key=f"ed_hab_{os_num_atual}")
                    ed_data_at = col_e4b.text_input("Data Atendimento", value=str(dados_ed.get("DATA DE ATENDIMENTO", "")), key=f"ed_dat_{os_num_atual}")
                    ed_equipamento = col_e5.text_input("Equipamento", value=str(dados_ed.get("EQUIPAMENTO", "")), key=f"ed_eq_{os_num_atual}")

                    col_e6, col_e7, col_e8, col_e9 = st.columns(4)
                    ed_hora_in = col_e6.text_input("Hora Entrada", value=str(dados_ed["HORA DE ENTRADA"]), key=f"ed_hin_{os_num_atual}")
                    ed_hora_out = col_e7.text_input("Hora Saída", value=str(dados_ed["HORA DE SAÍDA"]), key=f"ed_hout_{os_num_atual}")

                    opcoes_func = ["SIM", "NÃO", "PARCIALMENTE"]
                    idx_func = opcoes_func.index(str(dados_ed["EQUIPAMENTO FUNCIONANDO?"])) if str(dados_ed["EQUIPAMENTO FUNCIONANDO?"]) in opcoes_func else 0
                    ed_func = col_e8.selectbox("Funcionando?", opcoes_func, index=idx_func, key=f"ed_func_{os_num_atual}")
                    ed_tecnico = col_e9.text_input("Técnico", value=str(dados_ed["TECNICO"]), key=f"ed_tec_{os_num_atual}")

                    ed_problema = st.text_area("Problema Relatado", value=str(dados_ed["PROBLEMA"]), key=f"ed_prob_{os_num_atual}")
                    ed_parecer = st.text_area("Parecer Técnico", value=str(dados_ed["PARECER TECNICO"]), key=f"ed_par_{os_num_atual}")

                    # --- MEIO: ASSISTENTE DE PADRONIZAÇÃO DE PEÇAS ---
                    caminho_pecas = Path(__file__).parent / "pecas.csv"
                    if caminho_pecas.exists():
                        try:
                            df_pecas_cat = pd.read_csv(caminho_pecas, sep=None, engine="python", encoding="utf-8-sig").fillna("")
                        except UnicodeDecodeError:
                            df_pecas_cat = pd.read_csv(caminho_pecas, sep=None, engine="python", encoding="latin-1").fillna("")
                        col_pecas = df_pecas_cat.iloc[:, 0].astype(str).str.strip()
                        lista_pecas_cat = sorted([p for p in col_pecas.unique().tolist() if p and p.upper() not in ("PECA", "PEÇA")])
                    else:
                        lista_pecas_cat = []

                    if f"ed_pu_txt_{os_num_atual}" not in st.session_state:
                        st.session_state[f"ed_pu_txt_{os_num_atual}"] = str(dados_ed["PECAS USADAS"])
                    if f"ed_pn_txt_{os_num_atual}" not in st.session_state:
                        st.session_state[f"ed_pn_txt_{os_num_atual}"] = str(dados_ed["PECAS NECESSARIAS"])

                    st.markdown("**🔩 Padronizar Peças do Catálogo (Formatar Rascunho para PDF Oficial):**")
                    c_p1, c_p2, c_p3, c_p4 = st.columns([1.2, 1, 1, 2.5])
                    destino_peca = c_p1.selectbox("Inserir em:", ["PEÇAS USADAS", "PEÇAS NECESSÁRIAS"], key=f"dest_p_{os_num_atual}")
                    qtd_ed_p = c_p2.number_input("Qtd", min_value=1, value=1, step=1, key=f"qtd_p_{os_num_atual}")
                    un_ed_p = c_p3.selectbox("Unid.", ["PÇ", "UN", "MT", "KG", "LT", "CX", "JG"], key=f"un_p_{os_num_atual}")
                    peca_ed_sel = c_p4.selectbox("Peça do Catálogo", [""] + lista_pecas_cat, key=f"sel_p_{os_num_atual}")

                    c_p5, c_p6 = st.columns([3, 1])
                    comp_ed_p = c_p5.text_input("Detalhe / Medida (ex: DE 5HP, 1/2)", key=f"comp_p_{os_num_atual}").strip().upper()
                    limpar_antes = c_p6.checkbox("Substituir rascunho", value=False, key=f"sub_p_{os_num_atual}")

                    if st.button("➕ Inserir Peça Formatada na O.S.", key=f"btn_add_p_{os_num_atual}"):
                        if peca_ed_sel:
                            linha_formatada = f"{qtd_ed_p:02d} {un_ed_p} {peca_ed_sel}" + (f" {comp_ed_p}" if comp_ed_p else "")
                            chave_alvo = f"ed_pu_txt_{os_num_atual}" if destino_peca == "PEÇAS USADAS" else f"ed_pn_txt_{os_num_atual}"
                            texto_atual = "" if limpar_antes else st.session_state[chave_alvo].strip()
                            st.session_state[chave_alvo] = (texto_atual + "\n" + linha_formatada).strip()
                            st.rerun()

                    # --- PARTE 2: PEÇAS, FOTOS E BOTÃO DE SALVAR ---
                    with st.form(key=f"form_edicao_{os_num_atual}"):
                        ed_pecas_usadas = st.text_area("Peças Usadas", key=f"ed_pu_txt_{os_num_atual}")
                        ed_pecas_nec = st.text_area("Peças Necessárias", key=f"ed_pn_txt_{os_num_atual}")

                        # Mostra as fotos já anexadas com prévia visual e opção de exclusão
                        fotos_atuais_str = str(dados_ed.get("FOTOS", "")).strip()
                        lista_fotos_atuais = [f.strip() for f in fotos_atuais_str.split(",") if f.strip() and f.strip().lower() != "nan"]

                        fotos_para_remover = []

                        if lista_fotos_atuais:
                            st.markdown(f"**📸 Fotos já anexadas nesta O.S. ({len(lista_fotos_atuais)}):**")
                            cols_prev = st.columns(min(len(lista_fotos_atuais), 2))
                            for i, nome_f in enumerate(lista_fotos_atuais):
                                caminho_prev = pasta_fotos / nome_f
                                with cols_prev[i % 2]:
                                    if caminho_prev.exists():
                                        st.image(str(caminho_prev), caption=nome_f, use_container_width=True)
                                    else:
                                        st.caption(nome_f)

                            fotos_para_remover = st.multiselect(
                                "🗑️ Selecione fotos antigas que deseja APAGAR desta O.S.:",
                                options=lista_fotos_atuais,
                                key=f"del_fotos_{dados_ed['O.S. NUMERO']}"
                            )
                        else:
                            st.info("📸 Nenhuma foto anexada nesta O.S. ainda.")

                        # Upload para acrescentar novas fotos sem apagar as que foram mantidas
                        novas_fotos_ed = st.file_uploader(
                            "➕ Anexar Novas Fotos a esta O.S.",
                            accept_multiple_files=True,
                            key=f"up_fotos_{dados_ed['O.S. NUMERO']}"
                        )

                        salvar_edicao = st.form_submit_button("💾 Salvar Edição e Atualizar Fotos", type="primary")

                        if salvar_edicao:
                            pasta_fotos.mkdir(exist_ok=True)

                            # 1. Remove as fotos marcadas para exclusão (do disco e do GitHub)
                            fotos_mantidas = []
                            for nome_f in lista_fotos_atuais:
                                if nome_f in fotos_para_remover:
                                    arq_local = pasta_fotos / nome_f
                                    if arq_local.exists():
                                        arq_local.unlink()
                                    deletar_no_github(f"fotos_os/{nome_f}", f"Remove foto {nome_f} da OS {dados_ed['O.S. NUMERO']}")
                                else:
                                    fotos_mantidas.append(nome_f)

                            # 2. Descobre o maior número de foto já usado para nunca repetir nome
                            numeros_usados = []
                            for nome_f in fotos_mantidas:
                                try:
                                    num_str = nome_f.split("_foto")[1].split(".")[0]
                                    numeros_usados.append(int(num_str))
                                except Exception:
                                    pass
                            proximo_idx_foto = (max(numeros_usados) + 1) if numeros_usados else 1

                            novos_nomes = []
                            if novas_fotos_ed:
                                for offset, foto in enumerate(novas_fotos_ed):
                                    try:
                                        num_foto = proximo_idx_foto + offset
                                        nome_arq = f"OS_{dados_ed['O.S. NUMERO']}_foto{num_foto}.jpg"
                                        caminho_f = pasta_fotos / nome_arq

                                        foto.seek(0)
                                        img = Image.open(foto)
                                        img = ImageOps.exif_transpose(img)
                                        if img.mode != "RGB":
                                            img = img.convert("RGB")

                                        img.thumbnail((1200, 1200))
                                        img.save(caminho_f, format="JPEG", quality=85)

                                        salvar_no_github(caminho_f, f"fotos_os/{nome_arq}", f"Adiciona foto {nome_arq} na OS {dados_ed['O.S. NUMERO']}")
                                        novos_nomes.append(nome_arq)
                                    except Exception as erro:
                                        st.error(f"Erro ao processar foto: {erro}")

                            todas_fotos_finais = fotos_mantidas + novos_nomes

                            # 3. Atualiza os dados na linha exata do DataFrame
                            resumo_de_atendimento.loc[idx_ed, "CLIENTE"] = ed_cliente
                            resumo_de_atendimento.loc[idx_ed, "CONTATO"] = ed_contato
                            resumo_de_atendimento.loc[idx_ed, "DATA DE ABERTURA"] = ed_data_ab
                            resumo_de_atendimento.loc[idx_ed, "HORA DE ABERTURA"] = ed_hora_ab
                            resumo_de_atendimento.loc[idx_ed, "DATA DE ATENDIMENTO"] = ed_data_at
                            resumo_de_atendimento.loc[idx_ed, "HORA DE ENTRADA"] = ed_hora_in
                            resumo_de_atendimento.loc[idx_ed, "HORA DE SAÍDA"] = ed_hora_out
                            resumo_de_atendimento.loc[idx_ed, "EQUIPAMENTO"] = ed_equipamento
                            resumo_de_atendimento.loc[idx_ed, "PROBLEMA"] = ed_problema
                            resumo_de_atendimento.loc[idx_ed, "PARECER TECNICO"] = ed_parecer
                            resumo_de_atendimento.loc[idx_ed, "PECAS USADAS"] = ed_pecas_usadas
                            resumo_de_atendimento.loc[idx_ed, "PECAS NECESSARIAS"] = ed_pecas_nec
                            resumo_de_atendimento.loc[idx_ed, "EQUIPAMENTO FUNCIONANDO?"] = ed_func
                            resumo_de_atendimento.loc[idx_ed, "TECNICO"] = ed_tecnico
                            resumo_de_atendimento.loc[idx_ed, "FOTOS"] = ", ".join(todas_fotos_finais)

                            # 4. Salva no disco e sincroniza com o GitHub
                            resumo_de_atendimento.fillna("").to_csv(caminho, index=False, sep=";", encoding="utf-8-sig")
                            salvar_no_github(caminho, "resumo de atendimento.csv", f"Edita OS {dados_ed['O.S. NUMERO']}")

                            st.success(f"✅ O.S. {dados_ed['O.S. NUMERO']} atualizada com sucesso!")
                            st.rerun()


                # --- PDF DA O.S. SELECIONADA LOGO ABAIXO DO BOTÃO DE SALVAR ---
                st.markdown("#### 📄 PDF desta Ordem de Serviço")
                pdf_antigo = gerar_pdf_os(dados_ed, pasta_fotos)

                col_pdf1, col_pdf2 = st.columns(2)

                with col_pdf1:
                    st.download_button(
                        label=f"⬇️ Baixar PDF da O.S. {dados_ed['O.S. NUMERO']}",
                        data=pdf_antigo,
                        file_name=f"OS_{dados_ed['O.S. NUMERO']}_{dados_ed['CLIENTE']}.pdf",
                        mime="application/pdf",
                        use_container_width=True
                    )

                with col_pdf2:
                    if st.button(f"🖨️ Imprimir O.S. {dados_ed['O.S. NUMERO']} Direto", use_container_width=True, key=f"btn_print_{dados_ed['O.S. NUMERO']}"):
                        b64_print = base64.b64encode(pdf_antigo).decode("utf-8")
                        html_impressao = """
                        <script>
                            const byteCharacters = atob("__B64__");
                            const byteNumbers = new Array(byteCharacters.length);
                            for (let i = 0; i < byteCharacters.length; i++) {
                                byteNumbers[i] = byteCharacters.charCodeAt(i);
                            }
                            const byteArray = new Uint8Array(byteNumbers);
                            const blob = new Blob([byteArray], {type: 'application/pdf'});
                            const blobUrl = URL.createObjectURL(blob);
                            const printWindow = window.open(blobUrl, '_blank');
                            if (printWindow) {
                                printWindow.onload = function() {
                                    printWindow.focus();
                                    printWindow.print();
                                };
                            }
                        </script>
                        """.replace("__B64__", b64_print)
                        components.html(html_impressao, height=0, width=0)

                # Pré-visualização direta do PDF (sem expander aninhado)
                b64_prev = base64.b64encode(pdf_antigo).decode("utf-8")
                st.markdown(
                    f'<iframe src="data:application/pdf;base64,{b64_prev}" width="100%" height="600" type="application/pdf"></iframe>',
                    unsafe_allow_html=True
                )

           
                        # --- 1. GRÁFICO DE BARRAS (RANKING CONTRATO VS AVULSO) ---
            with st.expander("📊 Ranking de Atendimentos por Cliente / Filial", expanded=False):
                if "TIPO" not in df_clientes.columns:
                    df_clientes["TIPO"] = "AVULSO"
                df_clientes["TIPO"] = df_clientes["TIPO"].replace("", "AVULSO")

                mapa_tipo = dict(zip(df_clientes["CLIENTE"], df_clientes["TIPO"]))
                df_grafico = resumo_de_atendimento[resumo_de_atendimento["CLIENTE"] != ""].copy()
                df_grafico["TIPO_CLIENTE"] = df_grafico["CLIENTE"].map(mapa_tipo).fillna("AVULSO")

                filtro_tipo_graf = st.radio(
                    "Filtrar visualização do gráfico de barras por:",
                    ["TODOS", "CONTRATO", "AVULSO"],
                    horizontal=True,
                    key="filtro_tipo_grafico"
                )

                if filtro_tipo_graf != "TODOS":
                    df_grafico = df_grafico[df_grafico["TIPO_CLIENTE"] == filtro_tipo_graf]

                if not df_grafico.empty:
                    df_cliente = (
                        df_grafico.groupby(["CLIENTE", "TIPO_CLIENTE"])
                        .size()
                        .reset_index(name="QUANTIDADE")
                        .sort_values(by="QUANTIDADE", ascending=False)
                    )

                    fig_cliente = px.bar(
                        df_cliente,
                        x="CLIENTE",
                        y="QUANTIDADE",
                        color="TIPO_CLIENTE",
                        text="QUANTIDADE",
                        title=f"Chamados por Cliente / Filial ({filtro_tipo_graf})",
                        labels={"CLIENTE": "Cliente / Filial", "QUANTIDADE": "Qtd. de O.S.", "TIPO_CLIENTE": "Modalidade"},
                        color_discrete_map={"CONTRATO": "#1f77b4", "AVULSO": "#ff7f0e"}
                    )
                    fig_cliente.update_traces(textposition="outside")
                    fig_cliente.update_layout(xaxis_tickangle=-35)
                    st.plotly_chart(fig_cliente, use_container_width=True)
                else:
                    st.info(f"Nenhum atendimento registrado para clientes do tipo **{filtro_tipo_graf}**.")

            # --- 2. GRÁFICO DE PIZZA PERSONALIZADO (APENAS CLIENTES SELECIONADOS) ---
            with st.expander("🥧 Comparativo em Pizza (Clientes Selecionados)", expanded=False):
                clientes_com_os = sorted(resumo_de_atendimento[resumo_de_atendimento["CLIENTE"] != ""]["CLIENTE"].unique().tolist())

                # Sugere por padrão os 5 clientes com mais chamados, mas você pode adicionar ou remover qualquer um
                top_5_padrao = (
                    resumo_de_atendimento[resumo_de_atendimento["CLIENTE"] != ""]["CLIENTE"]
                    .value_counts()
                    .head(5)
                    .index.tolist()
                )

                clientes_pizza = st.multiselect(
                    "Escolha os clientes ou filiais que deseja comparar no gráfico de pizza:",
                    options=clientes_com_os,
                    default=top_5_padrao,
                    key="multiselect_pizza_clientes"
                )

                if clientes_pizza:
                    df_pizza = resumo_de_atendimento[resumo_de_atendimento["CLIENTE"].isin(clientes_pizza)]
                    contagem_pizza = df_pizza["CLIENTE"].value_counts().reset_index()
                    contagem_pizza.columns = ["CLIENTE", "QUANTIDADE"]

                    fig_pizza = px.pie(
                        contagem_pizza,
                        names="CLIENTE",
                        values="QUANTIDADE",
                        title="Proporção de Atendimentos entre os Clientes Escolhidos",
                        hole=0.35  # Estilo rosca moderno (fácil de ler as porcentagens)
                    )
                    fig_pizza.update_traces(textinfo="percent+label+value")
                    st.plotly_chart(fig_pizza, use_container_width=True)
                else:
                    st.info("Selecione pelo menos um cliente acima para montar o gráfico de pizza.")
                    
                       
            # Métricas rápidas no topo
            col1, col2, col3 = st.columns(3)
            col1.metric("Total de O.S.", len(resumo_de_atendimento))
            col2.metric("Funcionando (SIM)", (resumo_de_atendimento["EQUIPAMENTO FUNCIONANDO?"] == "SIM").sum())
            col3.metric("Pendentes (NÃO / PARCIAL)", (resumo_de_atendimento["EQUIPAMENTO FUNCIONANDO?"] != "SIM").sum())
            st.divider()

    elif senha_digitada != "":
        st.error("❌ Senha incorreta.")



# PARA RODAR CODIGO COLE ESSE COMANDO NO TERMINAL:  python -m streamlit run "c:/Users/Igor/OneDrive/Área de Trabalho/PYTHON/COD. RESUMO DE ATENDIMENTO/resumo deatendimento2/RESUMO DE ATENDIMENTO2.py"
