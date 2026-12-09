"""Parcelas em lista, com acesso direto aos detalhes."""
import fonte
import tkinter as tk
from datetime import date

from material_ui import (
    Frame, Button, IconButton, Scrollbar, RolagemCanvas, TEXT, MUTED, INSET,
    HOVER, EDGE, fundo, vincular_rolagem,
)
from modelo import moeda, situacao
from editorial_ui import CARTAO
from movimento import palco, tween, misturar, ENTRADA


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
    ALTURA_LINHA = 62
    RESPIRO = 8  # vão entre uma carta e a próxima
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
        self.cor_carta = CARTAO
        self.cor_carta_acesa = misturar(CARTAO, TEXT, .06)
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
            texto = self.cabecalho.create_text(0, 0, text=titulo, fill=TEXT, font=(fonte.FAMILIA,10,'bold'))
            self.colunas.append(texto)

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
            botao.configure(bg=self.cor_carta)
            botao.surface_color = self.cor_carta
            botao.bind('<FocusIn>', lambda e, n=i: self.mostrar_linha(n), add='+')
            vincular_rolagem(botao, self.rolagem.roda)
            self.botoes.append(botao)
            self.janelas.append(self.corpo.create_window(0, 0, window=botao))
            cor = '#edba99' if not paga and not cancelada and p['vencimento'] < hoje else TEXT
            tag = f'parcela-{p["id"]}'
            # Cada parcela é uma carta arredondada; a carta inteira abre os detalhes.
            divisor = self.corpo.create_polygon(cantos(0, 0, 1, 1, 14), smooth=True, splinesteps=12,
                                                fill=self.cor_carta, outline='', tags=(tag, 'detalhe', 'carta'))
            self.corpo.tag_bind(tag, '<Enter>', lambda e, item=divisor: self.realcar(item, True), add='+')
            self.corpo.tag_bind(tag, '<Leave>', lambda e, item=divisor: self.realcar(item, False), add='+')
            valores = (p['numero'], self.data(p['vencimento']), moeda(p['valor']), estado, self.data(p['data_pagamento']))
            textos = [
                self.corpo.create_text(0, 0, text=valor, fill=cor if coluna == 3 else MUTED if coluna == 4 else TEXT,
                                       font=(fonte.FAMILIA,11,'bold' if coluna == 0 else 'normal'), tags=(tag,'detalhe'))
                for coluna, valor in enumerate(valores)
            ]
            self.linhas.append((divisor, textos))
            self.corpo.tag_bind(tag, '<Button-1>', lambda e, pid=p['id']: abrir(pid))
        self.corpo.tag_bind('detalhe', '<Enter>', lambda e: self.corpo.configure(cursor='hand2'))
        self.corpo.tag_bind('detalhe', '<Leave>', lambda e: self.corpo.configure(cursor=''))
        self.corpo.bind('<Configure>', self.desenhar)
        vincular_rolagem(self.corpo, self.rolagem.roda)
        vincular_rolagem(self.cabecalho, self.rolagem.roda)
        palco(self).entrar(self, self.entrar)

    def entrar(self, atraso, ordem=0):
        """As linhas acendem em cascata e os botões crescem em pop, uma a uma."""
        if atraso is None:
            return
        fundo_corpo = self.corpo.cget('bg')
        for i, (carta, textos) in enumerate(self.linhas):
            espera = atraso + min(i, 12) * 0.04
            finais = [(item, self.corpo.itemcget(item, 'fill')) for item in (carta, *textos)]
            for item, _ in finais:
                self.corpo.itemconfigure(item, fill=fundo_corpo)

            def aplicar(t, finais=finais):
                for item, final in finais:
                    self.corpo.itemconfigure(item, fill=misturar(fundo_corpo, final, t) if t < 1 else final)
            tween(self.corpo, 0.40, aplicar, ENTRADA, atraso=espera, imediato=False)
            botao = self.botoes[i]
            if hasattr(botao, 'surgir'):
                botao.surgir(espera + 0.05)

    def realcar(self, carta, ativo):
        self.corpo.itemconfigure(carta, fill=self.cor_carta_acesa if ativo else self.cor_carta)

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
        for x, titulo in zip(self.centros, self.colunas):
            self.cabecalho.coords(titulo, x, 25)
        colunas_texto = (*self.centros[:4], self.centros[5])
        for i, (divisor, textos) in enumerate(self.linhas):
            y = 12 + (i + .5) * self.ALTURA_LINHA
            meio_vao = self.RESPIRO / 2
            self.corpo.coords(divisor, *cantos(0, y - self.ALTURA_LINHA/2 + meio_vao,
                                                largura, y + self.ALTURA_LINHA/2 - meio_vao, 14))
            for coluna, texto in zip(colunas_texto, textos):
                self.corpo.coords(texto, coluna, y)
            self.corpo.coords(self.janelas[i], self.centros[4], y)
