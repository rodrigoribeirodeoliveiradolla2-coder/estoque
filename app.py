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
            'diluente_pct', 'dens_cat', 'dens_dil', 'preco_kg',
            'preco_cat_kg', 'preco_dil_kg']
COLS_MOV = ['data', 'usuario', 'material', 'tipo', 'peso_g']

# TROQUE AS SENHAS ANTES DE USAR DE VERDADE.
USUARIOS = {'Antônio': '1111', 'Valentim': '2222', 'Rodrigo': '3333'}


def linha(nome, base=0, cat=0, dil=0):
    return {'material': nome, 'densidade_g_ml': 1.0, 'partes_base': base,
            'partes_cat': cat, 'diluente_pct': dil, 'dens_cat': 1.0,
            'dens_dil': 1.0, 'preco_kg': 0.0,
            'preco_cat_kg': 0.0, 'preco_dil_kg': 0.0}


# ATENCAO: confira as densidades (g/ml) na aba Cadastro.
PADRAO = pd.DataFrame([
    linha('Primer KP350', 5, 1, 17),
    linha('Massa'), linha('Tinta'), linha('Verniz'), linha('Thinner'),
    linha('Catalisador'), linha('Fita'), linha('Lixa')])


def carregar(arq, cols, padrao=None):
    if os.path.exists(arq):
        df = pd.read_csv(arq)
    elif padrao is not None:
        df = padrao.copy()
    else:
        df = pd.DataFrame(columns=cols)
    for c in cols:
        if c not in df.columns:
            df[c] = ''
    return df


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


def registrar(usuario, material, tipo, peso_g):
    mov = carregar(ARQ_MOV, COLS_MOV)
    if peso_g <= 0:
        return False, 'Peso invalido.'
    if tipo == 'Uso' and peso_g > saldo(mov, material):
        return False, f'Saldo insuficiente: {saldo(mov, material):.0f} g.'
    nova = pd.DataFrame([{
        'data': datetime.now().strftime('%d/%m/%Y %H:%M'),
        'usuario': usuario, 'material': material, 'tipo': tipo,
        'peso_g': peso_g}])
    pd.concat([mov, nova], ignore_index=True).to_csv(ARQ_MOV, index=False)
    return True, f'{tipo} de {peso_g:.0f} g em {material} registrada!'


if 'usuario' not in st.session_state:
    st.title('Entrar')
    nome = st.selectbox('Quem e voce?', list(USUARIOS))
    senha = st.text_input('Senha', type='password')
    if st.button('Entrar'):
        if senha == USUARIOS[nome]:
            st.session_state['usuario'] = nome
            st.rerun()
        else:
            st.error('Senha errada.')
    st.stop()

usuario = st.session_state['usuario']
st.title('Estoque por peso')
col_a, col_b = st.columns([4, 1])
col_a.caption(f'Logado como {usuario}')
if col_b.button('Sair'):
    del st.session_state['usuario']
    st.rerun()

mat = carregar(ARQ_MAT, COLS_MAT, PADRAO)
for c in ['preco_kg', 'preco_cat_kg', 'preco_dil_kg']:
    mat[c] = pd.to_numeric(mat[c], errors='coerce').fillna(0.0)
aba1, aba2, aba3, aba4 = st.tabs(['Estoque', 'Receita', 'Cadastro', 'Meu uso'])

with aba3:
    st.write('Cadastre cada material uma vez. Densidade em g/ml. '
             'Proporcao: partes_base para partes_cat (0 se nao tem). '
             'diluente_pct e a porcentagem sobre a mistura.')
    mat = st.data_editor(mat, num_rows='dynamic', key='mat_ed')
    if st.button('Salvar cadastro'):
        mat.to_csv(ARQ_MAT, index=False)
        st.success('Cadastro salvo!')

nomes = [n for n in mat['material'].dropna().tolist() if n]

with aba1:
    if 'aviso' in st.session_state:
        st.success(st.session_state.pop('aviso'))
    if 'erro' in st.session_state:
        st.error(st.session_state.pop('erro'))
    peso = peso_da_foto('est')
    st.subheader(f'Peso para lancar: {peso:.0f} g')
    mov = carregar(ARQ_MOV, COLS_MOV)
    for i, n in enumerate(nomes):
        c1, c2, c3, c4 = st.columns([3, 2, 2, 2])
        c1.write(f'**{n}**')
        c2.write(f'{saldo(mov, n):.0f} g')
        for coluna, tipo in ((c3, 'Entrada'), (c4, 'Uso')):
            if coluna.button(tipo, key=f'{tipo}_{i}'):
                ok, msg = registrar(usuario, n, tipo, peso)
                st.session_state['aviso' if ok else 'erro'] = msg
                st.rerun()
    st.subheader('Historico')
    st.dataframe(mov.iloc[::-1])

with aba2:
    if not nomes:
        st.warning('Cadastre um material na aba Cadastro.')
    else:
        material = st.selectbox('Material', nomes, key='rec_mat')
        peso = peso_da_foto('rec')
        r = mat[mat.material == material].iloc[0]
        if r.partes_base > 0 and r.densidade_g_ml > 0 and peso > 0:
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
            c_base = peso / 1000 * r.preco_kg
            c_cat = cat_ml * r.dens_cat / 1000 * r.preco_cat_kg
            c_dil = dil_ml * r.dens_dil / 1000 * r.preco_dil_kg
            st.subheader('Custo')
            st.write(f'{material}: R$ {c_base:.2f}')
            st.write(f'Catalisador: R$ {c_cat:.2f}')
            st.write(f'Diluente: R$ {c_dil:.2f}')
            st.write(f'**Total da mistura: R$ {c_base + c_cat + c_dil:.2f}**')
            if st.button('Registrar uso do primer', key='rec_btn'):
                ok, msg = registrar(usuario, material, 'Uso', peso)
                st.success(msg) if ok else st.error(msg)
        elif r.partes_base <= 0:
            st.info('Esse material nao tem proporcao cadastrada.')

with aba4:
    mov = carregar(ARQ_MOV, COLS_MOV)
    meu = mov[(mov.tipo == 'Uso') & (mov.usuario == usuario)]
    if meu.empty:
        st.info('Voce ainda nao registrou nenhum uso.')
    else:
        resumo = meu.groupby('material').peso_g.sum().reset_index()
        resumo = resumo.merge(mat[['material', 'preco_kg']],
                              on='material', how='left')
        resumo['custo_rs'] = resumo.peso_g / 1000 * resumo.preco_kg.fillna(0)
        st.subheader('Total usado por material')
        st.dataframe(resumo)
        st.write(f'**Total gasto: R$ {resumo.custo_rs.sum():.2f}**')
        st.subheader('Seus usos')
        st.dataframe(meu.iloc[::-1])
