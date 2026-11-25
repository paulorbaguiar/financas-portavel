"""Parcelas em colunas arredondadas, com acesso direto aos detalhes."""
import tkinter as tk
from datetime import date

from material_ui import (
    Frame, Button, IconButton, Scrollbar, RolagemCanvas, TEXT, MUTED, INSET,
    HOVER, SURFACE, BLUE, GREEN, YELLOW, fundo,
)
from modelo import moeda, situacao


def cantos(x1, y1, x2, y2, raio):
    r = max(0, min(raio, (x2-x1)/2, (y2-y1)/2))
    return (x1+r,y1, x2-r,y1, x2,y1, x2,y1+r, x2,y2-r, x2,y2,
            x2-r,y2, x1+r,y2, x1,y2, x1,y2-r, x1,y1+r, x1,y1)


class AcaoParcela(IconButton):
    def draw(self, event=None):
        w, h = self.winfo_width(), self.winfo_height()
        foco = self.focus_get() == self and not self.mouse_focus
        estado = (w, h, foco, self.hover, self.pressed)
        if estado == self.draw_state or min(w, h) < 2:
            return
        self.draw_state = estado
        self.delete('all')
        if self.hover or foco or self.pressed:
            self.create_polygon(cantos(4, 4, w-4, h-4, 12), smooth=True, splinesteps=24,
                                fill=HOVER, outline=MUTED if foco else HOVER)
        self.create_image(w/2, h/2, image=self.icon_image)


class TabelaParcelas(Frame):
    ALTURA_LINHA = 54
    TITULOS = ('Parcela', 'Vencimento', 'Valor', 'Situação', 'Ação', 'Pagamento')

    def __init__(self, parent, parcelas, cancelada, abrir, pagar=None):
        super().__init__(parent)
        self.parcelas = list(parcelas)
        self.botoes = []
        self.janelas = []
        self.colunas = []
        self.linhas = []
        self.largura = 0
        self.total = max(1, len(self.parcelas)) * self.ALTURA_LINHA + 24
        visual = dict(bg=fundo(self), highlightthickness=0, bd=0)
        self.cabecalho = tk.Canvas(self, height=50, **visual)
        self.cabecalho.grid(row=0, column=0, sticky='ew', pady=(0,8))
        altura = min(6, max(1, len(self.parcelas))) * self.ALTURA_LINHA + 24
        self.corpo = tk.Canvas(self, height=altura, yscrollincrement=1, **visual)
        self.corpo.grid(row=1, column=0, sticky='ew')
        self.rolagem = RolagemCanvas(self.corpo, passo=self.ALTURA_LINHA)
        barra = Scrollbar(self, command=self.rolagem.comando, roda=self.rolagem.roda)
        if len(self.parcelas) > 6:
            barra.grid(row=1, column=1, sticky='ns', padx=(6,0))
        self.corpo.configure(yscrollcommand=barra.set)
        self.columnconfigure(0, weight=1)

        for titulo in self.TITULOS:
            faixa = self.fundo_arredondado(self.cabecalho, SURFACE)
            texto = self.cabecalho.create_text(0, 0, text=titulo, fill=TEXT, font=('Segoe UI',10,'bold'))
            coluna = self.fundo_arredondado(self.corpo, INSET)
            self.colunas.append((faixa, texto, coluna))

        hoje = date.today().isoformat()
        for i, p in enumerate(self.parcelas):
            paga = bool(p['data_pagamento'])
            estado = 'Cancelada' if cancelada and not paga else situacao(p)
            if not paga and not cancelada and pagar:
                botao = Button(self.corpo, 'Pagar', lambda pid=p['id']: pagar(pid),
                               width=86, icon='check', primary=True)
            else:
                dica = f'Parcela {p["numero"]} · {estado}'
                if paga:
                    dica += ' · Pago ' + moeda(p['valor_pago'])
                botao = AcaoParcela(self.corpo, dica + ' · Ver detalhes', lambda pid=p['id']: abrir(pid),
                                    'check' if paga else 'close' if cancelada else 'more')
            botao.configure(bg=INSET)
            botao.bind('<FocusIn>', lambda e, n=i: self.mostrar_linha(n), add='+')
            botao.bind('<MouseWheel>', self.rolagem.roda, add='+')
            self.botoes.append(botao)
            self.janelas.append(self.corpo.create_window(0, 0, window=botao))
            cor = GREEN if paga else SURFACE if cancelada else YELLOW if p['vencimento'] < hoje else BLUE
            tag = f'parcela-{p["id"]}'
            selo = self.fundo_arredondado(self.corpo, cor, tag)
            valores = (p['numero'], self.data(p['vencimento']), moeda(p['valor']), estado, self.data(p['data_pagamento']))
            textos = [
                self.corpo.create_text(0, 0, text=valor, fill=MUTED if coluna == 4 else TEXT,
                                       font=('Segoe UI',11,'bold' if coluna == 0 else 'normal'), tags=(tag,'detalhe'))
                for coluna, valor in enumerate(valores)
            ]
            self.linhas.append((selo, textos))
            self.corpo.tag_bind(tag, '<Button-1>', lambda e, pid=p['id']: abrir(pid))
        self.corpo.tag_bind('detalhe', '<Enter>', lambda e: self.corpo.configure(cursor='hand2'))
        self.corpo.tag_bind('detalhe', '<Leave>', lambda e: self.corpo.configure(cursor=''))
        self.corpo.bind('<Configure>', self.desenhar)
        self.corpo.bind('<MouseWheel>', self.rolagem.roda)
        self.cabecalho.bind('<MouseWheel>', self.rolagem.roda)

    @staticmethod
    def fundo_arredondado(canvas, cor, tag=None):
        return canvas.create_polygon(0, 0, 0, 0, smooth=True, splinesteps=24,
                                     fill=cor, outline='', tags=(tag, 'detalhe') if tag else ())

    @staticmethod
    def data(valor):
        return date.fromisoformat(valor).strftime('%d/%m/%Y') if valor else '—'

    def mostrar_linha(self, indice):
        topo = 12 + indice * self.ALTURA_LINHA
        inicio = self.corpo.canvasy(0)
        altura = self.corpo.winfo_height()
        if topo < inicio:
            self.rolagem.comando('moveto', max(0, topo-12)/self.total)
        elif topo + self.ALTURA_LINHA > inicio + altura:
            self.rolagem.comando('moveto', (topo+self.ALTURA_LINHA+12-altura)/self.total)

    def desenhar(self, event=None):
        largura = self.corpo.winfo_width()
        if largura < 2 or largura == self.largura:
            return
        self.largura = largura
        self.corpo.configure(scrollregion=(0, 0, largura, self.total))
        passo = largura / len(self.TITULOS)
        self.centros = [(i + .5) * passo for i in range(len(self.TITULOS))]
        for x, (faixa, titulo, coluna) in zip(self.centros, self.colunas):
            x1, x2 = x-passo/2+5, x+passo/2-5
            self.cabecalho.coords(faixa, cantos(x1, 2, x2, 48, 22))
            self.cabecalho.coords(titulo, x, 25)
            self.corpo.coords(coluna, cantos(x1, 0, x2, self.total, 24))
        colunas_texto = (*self.centros[:4], self.centros[5])
        for i, (selo, textos) in enumerate(self.linhas):
            y = 12 + (i + .5) * self.ALTURA_LINHA
            x = self.centros[3]
            self.corpo.coords(selo, cantos(x-passo/2+9, y-16, x+passo/2-9, y+16, 16))
            for coluna, texto in zip(colunas_texto, textos):
                self.corpo.coords(texto, coluna, y)
            self.corpo.coords(self.janelas[i], self.centros[4], y)
