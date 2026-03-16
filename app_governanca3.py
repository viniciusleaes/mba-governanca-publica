# -*- coding: utf-8 -*-
"""
Created on Sun Mar 15 23:57:10 2026

@author: vinic
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import math
from itertools import combinations
from collections import Counter

# --- CONFIGURAÇÕES DA PÁGINA ---
st.set_page_config(page_title="Materialidade Pública", layout="wide")

# --- FUNÇÕES DE CÁLCULO ---
def calcular_n(populacao, erro_percentual, confianca=0.95):
    z = {0.90: 1.645, 0.95: 1.96, 0.99: 2.576}.get(confianca, 1.96)
    p = 0.5
    n0 = (z**2 * p * (1-p)) / (erro_percentual**2)
    n = n0 / (1 + (n0 - 1) / populacao)
    return math.ceil(n)

def extrair_temas(serie_temas):
    """Transforma colunas com ';' em uma lista flat de temas."""
    lista_total = []
    for row in serie_temas.dropna():
        temas = [t.strip().split(':')[0] for t in str(row).split(';')]
        lista_total.extend(temas)
    return lista_total

# --- INTERFACE SIDEBAR ---
with st.sidebar:
    st.title("⚙️ Configurações")
    uploaded_file = st.file_uploader("1. Carregue o arquivo CSV", type="csv")
    
    st.divider()
    st.header("📏 Amostragem")
    pop = st.number_input("População do Município", value=500000)
    erro_alvo = st.slider("Margem de Erro Alvo (%)", 1.0, 10.0, 5.0) / 100
    
    n_alvo = calcular_n(pop, erro_alvo)
    st.info(f"Amostra ideal para {erro_alvo*100}% de erro: **{n_alvo}**")

# --- CORPO PRINCIPAL ---
st.title("🏛️ Dashboard de Materialidade e Governança")

if uploaded_file:
    df = pd.read_csv(uploaded_file)
    n_atual = len(df)
    
    # --- CÁLCULO DO ERRO REAL DINÂMICO ---
    # Centralizado para evitar duplicidade
    z_score = 1.96  # 95% de confiança
    p = 0.5         # Máxima variabilidade
    
    if pop > 1:
        # Erro com Fator de Correção para População Finita
        parte_1 = (p * (1 - p)) / n_atual
        parte_2 = (pop - n_atual) / (pop - 1)
        
        if parte_2 > 0:
            erro_real = z_score * math.sqrt(parte_1 * parte_2)
        else:
            erro_real = 0
    else:
        erro_real = 0

    # --- EXIBIÇÃO DAS MÉTRICAS (APENAS UMA VEZ) ---
    col1, col2, col3 = st.columns(3)
    col1.metric("Amostra Coletada (n)", n_atual)
    col2.metric("Erro Amostral Atual", f"{erro_real*100:.2f}%", 
                help="Baseado na população informada na lateral.")
    
    status_label = "✅ Válido" if n_atual >= n_alvo else "⏳ Coletando..."
    col3.metric("Status vs Alvo", status_label)

    st.divider()

    # --- SELEÇÃO DINÂMICA E FILTROS ---
    cols = df.columns.tolist()
    # Tenta pré-selecionar a última coluna se for a de temas
    col_tema = st.selectbox("Selecione a coluna com os Temas Prioritários", cols, index=len(cols)-1)
    col_filtros = st.multiselect("Selecione colunas para Filtros (Região, Renda, etc.)", cols)

    # Aplicação de Filtros
    df_filtered = df.copy()
    for col in col_filtros:
        valores = st.multiselect(f"Filtrar {col}", df[col].unique())
        if valores:
            df_filtered = df_filtered[df_filtered[col].isin(valores)]
            # Recalcula n após filtro para o Pareto ser preciso
            n_atual_filtrado = len(df_filtered)

    # --- PROCESSAMENTO DO PARETO ---
    if not df_filtered.empty:
        temas_flat = extrair_temas(df_filtered[col_tema])
        counts = pd.Series(temas_flat).value_counts().reset_index()
        counts.columns = ['Tema', 'Frequência']
        counts = counts.sort_values('Frequência', ascending=False)
        counts['Acumulado_%'] = (counts['Frequência'].cumsum() / counts['Frequência'].sum()) * 100

        # --- GRÁFICO DE PARETO ---
        fig_pareto = go.Figure()
        fig_pareto.add_trace(go.Bar(x=counts['Tema'], y=counts['Frequência'], name="Frequência"))
        fig_pareto.add_trace(go.Scatter(x=counts['Tema'], y=counts['Acumulado_%'], name="% Acumulada", yaxis="y2", line=dict(color='red')))

        fig_pareto.update_layout(
            title=f"Gráfico de Pareto de Prioridades (n={len(df_filtered)})",
            yaxis=dict(title="Nº de Citações"),
            yaxis2=dict(title="Porcentagem Acumulada", overlaying="y", side="right", range=[0, 110]),
            legend=dict(x=0.8, y=1.1, orientation="h")
        )
        st.plotly_chart(fig_pareto, use_container_width=True)

        # --- MATRIZ DE CO-OCORRÊNCIA ---
        st.subheader("🔗 Matriz de Co-ocorrência")
        pares = []
        for row in df_filtered[col_tema].dropna():
            temas = sorted([t.strip().split(':')[0] for t in str(row).split(';')])
            for combo in combinations(temas, 2):
                pares.append(combo)
        
        if pares:
            count_pares = Counter(pares)
            df_corr = pd.DataFrame([(p[0], p[1], v) for p, v in count_pares.items()], columns=['Tema A', 'Tema B', 'Peso'])
            fig_corr = px.density_heatmap(df_corr, x='Tema A', y='Tema B', z='Peso', text_auto=True, color_continuous_scale="YlGnBu")
            st.plotly_chart(fig_corr, use_container_width=True)
        else:
            st.info("Não há combinações suficientes para gerar a matriz de correlação.")

        with st.expander("Visualizar Dados Filtrados"):
            st.write(df_filtered)
    else:
        st.error("Os filtros aplicados resultaram em uma base vazia.")