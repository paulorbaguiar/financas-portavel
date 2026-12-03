"""Família tipográfica do app, escolhida entre as instaladas na máquina.

'Segoe UI' não existe no Mac e o Tk caía numa fonte genérica. Aqui a primeira
família elegante disponível vira FAMILIA; os módulos leem fonte.FAMILIA na hora
de desenhar, então basta chamar escolher(root) uma vez ao criar a janela.
"""
from tkinter import font as tkfont

PREFERIDAS = ('Avenir Next', 'SF Pro Display', 'SF Pro Text', 'Helvetica Neue',
              'Segoe UI', 'Inter', 'Cantarell', 'DejaVu Sans')
FAMILIA = 'Segoe UI'
SERIFAS = ('Iowan Old Style', 'Charter', 'Georgia', 'DejaVu Serif')
SERIFA = 'Georgia'


def escolher(root):
    global FAMILIA, SERIFA
    try:
        instaladas = set(tkfont.families(root))
    except Exception:
        return FAMILIA
    for nome in PREFERIDAS:
        if nome in instaladas:
            FAMILIA = nome
            break
    for nome in SERIFAS:
        if nome in instaladas:
            SERIFA = nome
            break
    return FAMILIA
