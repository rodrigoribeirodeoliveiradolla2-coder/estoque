
import os
import re
from datetime import datetime

import pandas as pd
import pytesseract
import streamlit as st
from PIL import Image

ARQUIVO = "estoque.csv"
MATERIAIS = ["Massa", "Tinta", "Verniz", "Thinner", "Outro"]


def carregar():
    if os.path.exists(ARQUIVO):
        return pd.read_csv(ARQUIVO)
    return pd.DataFrame(columns=["data", "material", "tipo", "peso_kg"])


def salvar(df):
    df.to_csv(ARQUIVO, index=False)


def ler_peso(imagem):
    texto = pytesseract.image_to_string(
        imagem, config="--psm 7 -c tessedit_char_whitelist=0123456789.,"
    )
    achados = re.findall(r"\d+[.,]?\d*", texto)
    if achados:
        return float(achados[0].replace(",", "."))
    return 0.0


st.title("Estoque por peso")

df = carregar()

material = st.selectbox("Material", MATERIAIS)
tipo = st.radio("Movimento", ["Entrada", "Saída"], horizontal=True)

foto = st.camera_input("Tire a foto da balança")
if foto is None:
    foto = st.file_uploader("Ou envie uma foto", type=["jpg", "jpeg", "png"])

peso_lido = 0.0
if foto is not None:
    peso_lido = ler_peso(Image.open(foto))
    st.info(f"Peso lido na foto: {peso_lido} kg")

peso = st.number_input(
    "Confira o peso (kg)", min_value=0.0, value=peso_lido, step=0.01, format="%.2f"
)

if st.button("Registrar"):
    saldo = df[df.material == material].apply(
        lambda r: r.peso_kg if r.tipo == "Entrada" else -r.peso_kg, axis=1
    ).sum()
    if peso <= 0:
        st.error("Peso inválido.")
    elif tipo == "Saída" and peso > saldo:
        st.error(f"Saldo insuficiente. Tem só {saldo:.2f} kg.")
    else:
        nova = pd.DataFrame([{
            "data": datetime.now().strftime("%d/%m/%Y %H:%M"),
            "material": material, "tipo": tipo, "peso_kg": peso,
        }])
        df = pd.concat([df, nova], ignore_index=True)
        salvar(df)
        st.success("Registrado!")

st.subheader("Saldo por material")
if not df.empty:
    df["saldo"] = df.apply(lambda r: r.peso_kg if r.tipo == "Entrada" else -r.peso_kg, axis=1)
    st.dataframe(df.groupby("material")["saldo"].sum().rename("saldo (kg)"))
    st.subheader("Histórico")
    st.dataframe(df.drop(columns="saldo").iloc[::-1])
