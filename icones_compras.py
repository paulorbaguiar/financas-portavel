"""Catálogo Phosphor local (estilo duotone) e seletor de ícones; sem rede ou SVG em execução."""
import fonte
import json
import math
import unicodedata
from functools import lru_cache
from pathlib import Path
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk
from acentos import tinta
from formas import disco, forma
from material_ui import Frame, IconButton, texto, fundo, Combobox, TEXT, MUTED, INSET, EDGE, HOVER

PASTA=Path(__file__).resolve().parent/'recursos'/'phosphor'


@lru_cache(maxsize=1)
def catalogo():
    return json.loads((PASTA/'catalogo.json').read_text(encoding='utf-8'))


def normalizar(texto):
    return ''.join(c for c in unicodedata.normalize('NFD',texto.casefold()) if unicodedata.category(c)!='Mn')


def buscar(texto_busca='',categoria='Todos'):
    termos=normalizar(texto_busca).split()
    return [i for i in catalogo() if (categoria=='Todos' or i['categoria']==categoria)
        and all(t in normalizar(i['nome']+' '+i['id']+' '+i['categoria']) for t in termos)]


def validar_icone(identificador):
    if not isinstance(identificador,str) or (identificador and not any(i['id']==identificador for i in catalogo())):
        raise ValueError('Escolha um ícone da biblioteca disponível.')
    return identificador


def nome_icone(identificador):
    return next((i['nome'] for i in catalogo() if i['id']==identificador),'Compra e encomenda')


@lru_cache(maxsize=384)
def bitmap(identificador,tamanho,cor=TEXT):
    with Image.open(PASTA/'png'/f'{identificador}.png') as original:
        alpha=original.convert('RGBA').resize((tamanho,tamanho),Image.Resampling.LANCZOS).getchannel('A')
        imagem=Image.new('RGBA',(tamanho,tamanho),cor)
        imagem.putalpha(alpha)
        return imagem


@lru_cache(maxsize=256)
def bitmap_grande(identificador,tamanho,cor=TEXT,giro=0):
    """Desenho em 256 px (png-grande) para ícones grandes, já inclinado se pedido."""
    with Image.open(PASTA/'png-grande'/f'{identificador}.png') as original:
        alpha=original.convert('RGBA').getchannel('A').resize((tamanho,tamanho),Image.Resampling.LANCZOS)
    if giro:
        alpha=alpha.rotate(giro,resample=Image.Resampling.BICUBIC,expand=True)
    imagem=Image.new('RGBA',alpha.size,cor)
    imagem.putalpha(alpha)
    return imagem


def foto_grande(widget,identificador='',tamanho=220,cor=TEXT,giro=0):
    validar_icone(identificador)
    identificador=identificador or 'package'
    root=widget._root()
    if not hasattr(root,'_icones_compra'): root._icones_compra={}
    chave=('grande',identificador,tamanho,cor,giro)
    if chave not in root._icones_compra:
        root._icones_compra[chave]=ImageTk.PhotoImage(bitmap_grande(identificador,tamanho,cor,giro),master=root)
    return root._icones_compra[chave]


def foto(widget,identificador='',tamanho=44,cor=TEXT):
    validar_icone(identificador)
    identificador=identificador or 'package'
    root=widget._root()
    if not hasattr(root,'_icones_compra'): root._icones_compra={}
    chave=(identificador,tamanho,cor)
    if chave not in root._icones_compra:
        root._icones_compra[chave]=ImageTk.PhotoImage(bitmap(identificador,tamanho,cor),master=root)
    return root._icones_compra[chave]


def ilustracao(parent,identificador='',tamanho=44):
    label=texto(parent)
    label.foto=foto(label,identificador,tamanho)
    label.configure(image=label.foto)
    label.pack(anchor='center',pady=(0,8))
    return label


class ItemIcone(tk.Canvas):
    def __init__(self,parent,icone,selecionado,command):
        super().__init__(parent,width=1,height=92,bg=fundo(parent),highlightthickness=0,bd=0,takefocus=True,cursor='hand2')
        self.icone=icone;self.command=command;self.selecionado=selecionado;self.hover=False
        self.imagem=foto(self,icone['id'],36)
        self.bind('<Configure>',self.desenhar)
        self.bind('<FocusIn>',self.desenhar);self.bind('<FocusOut>',self.desenhar)
        self.bind('<Enter>',lambda e:self.realcar(True));self.bind('<Leave>',lambda e:self.realcar(False))
        self.bind('<Button-1>',self.ativar);self.bind('<Return>',self.ativar);self.bind('<space>',self.ativar)

    def realcar(self,valor):
        self.hover=valor;self.desenhar()

    def desenhar(self,event=None):
        self.delete('all')
        w,h=self.winfo_width(),self.winfo_height();r=14
        if w<2:return
        forma(self,4,4,w-4,h-4,r,HOVER if self.hover or self.selecionado else INSET,
            TEXT if self.focus_get()==self or self.selecionado else EDGE)
        self.create_image(w/2,29,image=self.imagem)
        self.create_text(w/2,68,text=self.icone['nome'],width=max(1,w-12),justify='center',fill=TEXT,font=(fonte.FAMILIA,9))

    def ativar(self,event=None):
        self.command(self.icone['id'])
        return 'break'


class SeletorIcones(Frame):
    """Abre dentro do formulário, logo abaixo do campo."""
    POR_PAGINA=15

    def __init__(self,parent,selecionado,ao_escolher,ao_fechar):
        super().__init__(parent)
        self.ao_escolher=ao_escolher;self.ao_fechar=ao_fechar;self.selecionado=selecionado;self.indice=0
        filtros=Frame(self);filtros.pack(fill='x',pady=(10,8))
        filtros.columnconfigure(0,weight=1);filtros.columnconfigure(1,weight=1)
        self.busca=tk.StringVar(self)
        self.categoria=tk.StringVar(self,value='Todos')
        texto(filtros,'Buscar ícone',muted=True).grid(row=0,column=0,pady=(0,4))
        texto(filtros,'Categoria',muted=True).grid(row=0,column=1,pady=(0,4))
        self.entrada=ttk.Entry(filtros,textvariable=self.busca,justify='center',style='Pill.TEntry',width=12)
        self.entrada.grid(row=1,column=0,sticky='ew',padx=(0,12))
        categorias=['Todos']+sorted({i['categoria'] for i in catalogo()})
        lista=Combobox(filtros,textvariable=self.categoria,values=categorias,state='readonly',justify='center',style='Pill.TCombobox',width=12)
        lista.grid(row=1,column=1,sticky='ew')
        for campo in (self.entrada,lista): campo.bind('<Escape>',self.fechar)
        self.grade=Frame(self);self.grade.pack(fill='x')
        for coluna in range(5): self.grade.columnconfigure(coluna,weight=1,uniform='icones')
        navegacao=Frame(self);navegacao.pack(fill='x',pady=(4,0))
        IconButton(navegacao,'Próxima página',lambda:self.pagina(1),'next').pack(side='right')
        self.contador=texto(navegacao,anchor='center',width=8);self.contador.pack(side='right')
        IconButton(navegacao,'Página anterior',lambda:self.pagina(-1),'back').pack(side='right')
        self.resumo=texto(navegacao,muted=True);self.resumo.pack(side='left')
        self.busca.trace_add('write',self.filtrar)
        self.categoria.trace_add('write',self.filtrar)
        self.filtrar()

    def filtrar(self,*args):
        self.indice=0
        self.resultados=buscar(self.busca.get(),self.categoria.get())
        self.mostrar()

    def pagina(self,delta):
        paginas=max(1,math.ceil(len(self.resultados)/self.POR_PAGINA))
        novo=max(0,min(paginas-1,self.indice+delta))
        if novo!=self.indice:self.indice=novo;self.mostrar()

    def mostrar(self):
        for widget in self.grade.winfo_children():widget.destroy()
        trecho=self.resultados[self.indice*self.POR_PAGINA:(self.indice+1)*self.POR_PAGINA]
        for n,icone in enumerate(trecho):
            ItemIcone(self.grade,icone,icone['id']==self.selecionado,self.escolher).grid(row=n//5,column=n%5,sticky='ew',padx=3,pady=3)
        if not trecho:texto(self.grade,'Nenhum ícone encontrado.').grid(row=0,column=0,columnspan=5,pady=20)
        self.resumo.configure(text=f'{len(self.resultados)} ícones · Phosphor (MIT)')
        self.contador.configure(text=f'{self.indice+1} / {max(1,math.ceil(len(self.resultados)/self.POR_PAGINA))}')

    def escolher(self,identificador):
        self.ao_escolher(identificador)
        self.fechar()

    def fechar(self,event=None):
        # Esc fecha só o seletor, não o formulário em volta.
        self.destroy()
        self.ao_fechar()
        return 'break'


class CampoIcone(Frame):
    def __init__(self,parent,valor=''):
        super().__init__(parent)
        self.valor=validar_icone(valor);self.seletor=None
        self.cor=TEXT
        linha=Frame(self);linha.pack(fill='x')
        self.preview=tk.Canvas(linha,width=48,height=48,bg=fundo(linha),highlightthickness=0,bd=0)
        self.preview.pack(side='left',padx=(0,12))
        self.nome=texto(linha,wraplength=180);self.nome.pack(side='left',padx=(0,10))
        self.botao=IconButton(linha,'Escolher ícone',self.alternar,'edit');self.botao.pack(side='left',padx=3)
        IconButton(linha,'Usar ícone padrão',lambda:self.set(''),'undo').pack(side='left',padx=3)
        self.atualizar()

    def get(self):return self.valor

    def pintar(self,cor):
        self.cor=cor;self.atualizar()

    def set(self,valor):
        self.valor=validar_icone(valor);self.atualizar()

    def atualizar(self):
        # A prévia é a mesma bolha das listas, já na cor escolhida.
        self.preview.delete('all')
        disco(self.preview,24,24,23,self.cor)
        self.preview.foto=foto(self.preview,self.valor,28,tinta(self.cor))
        self.preview.create_image(24,24,image=self.preview.foto)
        self.nome.configure(text=nome_icone(self.valor))

    def alternar(self):
        if self.seletor: self.seletor.fechar()
        else: self.abrir()

    def abrir(self):
        self.seletor=SeletorIcones(self,self.valor,self.set,self.fechou)
        self.seletor.pack(fill='x')
        self.seletor.entrada.focus_set()
        self.event_generate('<<Abriu>>')

    def fechou(self):
        self.seletor=None
        self.botao.focus_set()
