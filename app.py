
import os
import re
from datetime import datetime

import pandas as pd
import pytesseract
import streamlit as st
from PIL import Image

ARQ_MAT = 'materiais.csv'
ARQ_MOV = 'movimentos.csv'
COLS_MAT = ['material', 'densidade_g_ml', 'partes_base', 'partes_cat',
            'diluente_pct', 'dens_cat', 'dens_dil']
COLS_MOV = ['data', 'material', 'tipo', 'peso_g']

# ATENCAO: confira as densidades (g/ml) na aba Cadastro.
PADRAO = pd.DataFrame([{
    'material': 'Primer KP350', 'densidade_g_ml': 1.0, 'partes_base': 5,
    'partes_cat': 1, 'diluente_pct': 17, 'dens_cat': 1.0, 'dens_dil': 1.0}])


def carregar(arq, cols, padrao=None):
    if os.path.exists(arq):
        return pd.read_csv(arq)
    if padrao is not None:
        return padrao.copy()
    return pd.DataFrame(columns=cols)


def ler_peso(imagem):
    texto = pytesseract.image_to_string(
        imagem, config='--psm 7 -c tessedit_char_whitelist=0123456789.,')
    achados = re.findall(r'\d+[.,]?\d*', texto)
    if achados:
        return float(achados[0].replace(',', '.'))
    return 0.0


def peso_da_foto(chave):
    foto = st.camera_input('Foto da balanca', key=chave + '_cam')
    if foto is None:
        foto = st.file_uploader('Ou envie uma foto', type=['jpg', 'jpeg', 'png'],
                                key=chave + '_up')
    lido = 0.0
    if foto is not None:
        lido = ler_peso(Image.open(foto))
        st.info(f'Numero lido na foto: {lido}')
    unidade = st.radio('Unidade da balanca', ['g', 'kg'], horizontal=True,
                       key=chave + '_un')
    valor = st.number_input('Confira o peso', min_value=0.0, value=lido,
                            step=0.01, format='%.2f', key=f'{chave}_v_{lido}')
    return valor * 1000 if unidade == 'kg' else valor


def saldo(mov, material):
    sub = mov[mov.material == material]
    entradas = sub[sub.tipo == 'Entrada'].peso_g.sum()
    usos = sub[sub.tipo == 'Uso'].peso_g.sum()
    return entradas - usos


def registrar(material, tipo, peso_g):
    mov = carregar(ARQ_MOV, COLS_MOV)
    if peso_g <= 0:
        return False, 'Peso invalido.'
    if tipo == 'Uso' and peso_g > saldo(mov, material):
        return False, f'Saldo insuficiente: {saldo(mov, material):.0f} g.'
    nova = pd.DataFrame([{
        'data': datetime.now().strftime('%d/%m/%Y %H:%M'),
        'material': material, 'tipo': tipo, 'peso_g': peso_g}])
    pd.concat([mov, nova], ignore_index=True).to_csv(ARQ_MOV, index=False)
    return True, 'Registrado!'


st.title('Estoque por peso')
mat = carregar(ARQ_MAT, COLS_MAT, PADRAO)
aba1, aba2, aba3 = st.tabs(['Estoque', 'Receita', 'Cadastro'])

with aba3:
    st.write('Cadastre cada material uma vez. Densidade em g/ml. '
             'Proporcao: partes_base para partes_cat. '
             'diluente_pct e a porcentagem sobre a mistura.')
    mat = st.data_editor(mat, num_rows='dynamic', key='mat_ed')
    if st.button('Salvar cadastro'):
        mat.to_csv(ARQ_MAT, index=False)
        st.success('Cadastro salvo!')

nomes = [n for n in mat['material'].dropna().tolist() if n]

with aba1:
    if not nomes:
        st.warning('Cadastre um material na aba Cadastro.')
    else:
        material = st.selectbox('Material', nomes, key='est_mat')
        tipo = st.radio('Movimento', ['Entrada', 'Uso'], horizontal=True)
        peso = peso_da_foto('est')
        if st.button('Registrar', key='est_btn'):
            ok, msg = registrar(material, tipo, peso)
            st.success(msg) if ok else st.error(msg)
        mov = carregar(ARQ_MOV, COLS_MOV)
        st.subheader('Saldo (g)')
        st.dataframe(pd.DataFrame({
            'material': nomes,
            'saldo_g': [saldo(mov, n) for n in nomes]}))
        st.subheader('Historico')
        st.dataframe(mov.iloc[::-1])

with aba2:
    if not nomes:
        st.warning('Cadastre um material na aba Cadastro.')
    else:
        material = st.selectbox('Material', nomes, key='rec_mat')
        peso = peso_da_foto('rec')
        r = mat[mat.material == material].iloc[0]
        if peso > 0 and r.densidade_g_ml > 0:
            vol = peso / r.densidade_g_ml
            cat_ml = vol * r.partes_cat / r.partes_base
            mistura = vol + cat_ml
            dil_ml = mistura * r.diluente_pct / 100
            st.subheader('Receita')
            st.write(f'{material}: {vol:.0f} ml ({peso:.0f} g)')
            st.write(f'Catalisador: {cat_ml:.0f} ml '
                     f'({cat_ml * r.dens_cat:.0f} g)')
            st.write(f'Diluente a {r.diluente_pct:.0f}%: {dil_ml:.0f} ml '
                     f'({dil_ml * r.dens_dil:.0f} g)')
            if st.button('Registrar uso do primer', key='rec_btn'):
                ok, msg = registrar(material, 'Uso', peso)
                st.success(msg) if ok else st.error(msg)
