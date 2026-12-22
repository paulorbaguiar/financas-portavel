"""A cor e o ícone de cada compra como linguagem: bolha, parcelinhas e histórico.

A mesma compra tem a mesma cor em todos os lugares (`acentos.viva`), e nunca só
a cor: a bolha leva o ícone, o histórico diz os nomes ao passar o mouse.
"""
import fonte
from datetime import date
import tkinter as tk
import tkinter.font as tkfont
from acentos import tinta, viva
from formas import disco, forma
from icones_compras import foto
from material_ui import BG, TEXT, MUTED, EDGE, SURFACE, fundo
from movimento import na_janela, palco, tween, misturar, quartica, PADRAO, LONGO

OUTRAS = '#8b857c'
ALERTA = '#edba99'


def lembrar(widget, chave, valor):
    """Devolve o último valor mostrado com a chave e guarda o novo, para animar só a mudança."""
    memoria = widget._root().__dict__.setdefault('_valores_mostrados', {})
    anterior = memoria.get(chave)
    memoria[chave] = valor
    return anterior


def cortar(texto, medida, limite):
    if medida.measure(texto) <= limite:
        return texto
    while texto and medida.measure(texto + '…') > limite:
        texto = texto[:-1]
    return texto.rstrip() + '…' if texto else ''


class Bolha(tk.Canvas):
    """Círculo na cor da compra com o ícone; assinaturas levam a inicial do serviço."""
    def __init__(self, parent, cor, icone='', letra='', lado=40, bg=None):
        super().__init__(parent, width=lado, height=lado, bg=bg or str(fundo(parent)), bd=0, highlightthickness=0)
        self.lado = lado
        self.definir(cor, icone, letra)

    def definir(self, cor, icone='', letra=''):
        lado, meio = self.lado, self.lado / 2
        self.delete('all')
        disco(self, meio, meio, meio - 1, cor)
        self.imagem = None
        if letra:
            self.create_text(meio, meio, text=letra, fill=tinta(cor), font=(fonte.SERIFA, -round(lado * .52)))
        else:
            self.imagem = foto(self, icone, round(lado * .55), tinta(cor))
            self.create_image(meio, meio, image=self.imagem)


def inicial(nome):
    return next((c.upper() for c in nome if c.isalnum()), '')


def desenhar_parcelinhas(canvas, x, y, largura, altura, pagas, total, cor, apagada, tags='parcelinhas'):
    """Um traço por parcela, os pagos na cor da compra. `pagas` pode ser fracionário na animação."""
    if total < 1 or largura < 4:
        return
    vao = 3
    passo = min(30, (largura + vao) / total)
    if passo - vao < 3:  # Parcelas demais para contar: vira uma barra contínua.
        partes = [(x, min(largura, 30 * total), pagas / total)]
    else:
        partes = [(x + i * passo, passo - vao, max(0, min(1, pagas - i))) for i in range(total)]
    for inicio, largo, cheio in partes:
        forma(canvas, inicio, y, inicio + largo, y + altura, altura / 2, apagada, tags=tags)
        if cheio * largo >= 1:
            forma(canvas, inicio, y, inicio + largo * cheio, y + altura, altura / 2, cor, tags=tags)


class Parcelinhas(tk.Canvas):
    ALTURA = 5

    def __init__(self, parent, chave, pagas, total, cor, bg, apagada=None):
        super().__init__(parent, width=1, height=self.ALTURA + 2, bg=bg, bd=0, highlightthickness=0)
        self.total, self.pagas, self.cor = total, pagas, cor
        self.apagada = apagada or misturar(bg, TEXT, .17)
        anterior = lembrar(self, ('parcelinhas', chave), pagas)
        self.origem = 0 if anterior is None else min(anterior, total)
        self.exibidas = float(pagas)
        self.bind('<Configure>', self.desenhar)
        palco(self).entrar(self, self.entrar)

    def entrar(self, atraso, ordem=0):
        if atraso is None or self.origem == self.pagas or not na_janela(self):
            return
        def quadro(t):
            self.exibidas = self.origem + (self.pagas - self.origem) * t
            self.desenhar()
        self.exibidas = float(self.origem)
        self.desenhar()
        tween(self, LONGO, quadro, PADRAO, atraso=atraso + .12, imediato=False)

    def desenhar(self, event=None):
        self.delete('all')
        desenhar_parcelinhas(self, 0, 1, self.winfo_width(), self.ALTURA, self.exibidas, self.total,
                             self.cor, self.apagada)


class Historico(tk.Canvas):
    """Meses em colunas empilhadas pelas cores das compras: cheio é pago, contornado é a pagar."""
    ALTURA = 236
    BASE = 34
    TOPO = 52

    def __init__(self, parent, meses, atual, rotulo, moeda, ao_escolher):
        super().__init__(parent, height=self.ALTURA, bg=BG, bd=0, highlightthickness=0)
        self.meses, self.atual, self.rotulo, self.moeda = meses, atual, rotulo, moeda
        self.ao_escolher = ao_escolher
        self.escolhido = next((i for i, m in enumerate(meses) if m['mes'] == atual), 0)
        self.sobre = None
        self.entrada = 1.0
        self.fonte = tkfont.Font(self, family=fonte.FAMILIA, size=-13)
        self.forte = tkfont.Font(self, family=fonte.FAMILIA, size=-13, weight='bold')
        self.bind('<Configure>', self.desenhar)
        self.bind('<Motion>', lambda e: self.apontar(self.em(e.x)))
        self.bind('<Leave>', lambda e: self.apontar(None))
        self.bind('<Button-1>', self.clicar)
        palco(self).entrar(self, self.entrar)

    def entrar(self, atraso, ordem=0):
        if atraso is None:
            return
        def quadro(t):
            self.entrada = t
            self.desenhar()
        quadro(0.0)
        tween(self, .7, quadro, lambda t: t, atraso=atraso, imediato=False)

    def em(self, x):
        n = int(x / max(1, self.winfo_width()) * len(self.meses))
        return max(0, min(len(self.meses) - 1, n))

    def apontar(self, indice):
        if indice != self.sobre:
            self.sobre = indice
            self.configure(cursor='hand2' if indice is not None else '')
            self.desenhar()

    def clicar(self, event):
        self.ao_escolher(self.meses[self.em(event.x)]['mes'])

    def vencido(self, m):
        """Mês que já passou com parcela em aberto: não é futuro, é atraso."""
        return bool(m['aberto']) and m['mes'] < date.today().isoformat()[:7]

    def leitura(self):
        """Texto do mês apontado (ou do escolhido): os números que as colunas mostram."""
        m = self.meses[self.escolhido if self.sobre is None else self.sobre]
        partes = [f'pagas {self.moeda(m["pago"])}'] if m['pago'] or not m['aberto'] else []
        if m['aberto']:
            partes.append(('vencidas ' if self.vencido(m) else 'a pagar ') + self.moeda(m['aberto']))
        partes.append(f'compras feitas {self.moeda(m["contratado"])}')
        return self.rotulo(m['mes'], True), '  ·  '.join(partes)

    def desenhar(self, event=None):
        self.delete('all')
        w = self.winfo_width()
        if w < 40:
            return
        titulo, numeros = self.leitura()
        self.create_text(2, 14, text=titulo, anchor='w', fill=TEXT, font=self.forte, tags='leitura')
        x = 2 + self.forte.measure(titulo) + 14
        # Legenda à direita, só quando sobra lugar para ela ao lado da leitura.
        legenda = 150 if w - x - self.fonte.measure(numeros) > 170 else 0
        if legenda:
            for lx, nome, cor in ((w - 150, 'pago', OUTRAS), (w - 84, 'a pagar', misturar(OUTRAS, BG, .80))):
                forma(self, lx, 8, lx + 13, 21, 3, cor, OUTRAS)
                self.create_text(lx + 18, 14, text=nome, anchor='w', fill=MUTED, font=self.fonte)
        self.create_text(x, 14, text=cortar(numeros, self.fonte, w - x - legenda), anchor='w', fill=MUTED,
                         font=self.fonte, tags='leitura')
        base = self.ALTURA - self.BASE
        maior = max([m['pago'] + m['aberto'] for m in self.meses] + [1])
        escala = (base - self.TOPO) / maior
        passo = w / len(self.meses)
        barra = min(46, passo * .52)
        ativo = self.escolhido if self.sobre is None else self.sobre
        for n, m in enumerate(self.meses):
            cx = passo * (n + .5)
            if n in (self.escolhido, self.sobre):
                forma(self, cx - passo/2 + 3, 34, cx + passo/2 - 3, self.ALTURA - 2, 14,
                      SURFACE if n == self.escolhido else misturar(BG, SURFACE, .6))
            local = quartica(max(0.0, min(1.0, self.entrada * 1.8 - n * .06)))
            y = base
            blocos = [(p, p['pago'], False) for p in m['partes'] if p['pago']] + \
                     [(p, p['aberto'], True) for p in m['partes'] if p['aberto']]
            for i, (parte, valor, aberta) in enumerate(blocos):
                alto = valor * escala * local
                topo = y - alto
                cor = misturar(parte['cor'], BG, .80) if aberta else parte['cor']
                # Dois pixels de respiro entre blocos, sem sumir com os pequenos.
                if alto >= 1:
                    borda = misturar(misturar(parte['cor'], TEXT, .30), BG, .30) if aberta and alto >= 7 else ''
                    forma(self, cx - barra/2, topo, cx + barra/2, max(topo + 1, y - 2),
                          5 if i == len(blocos) - 1 else 2, cor, borda, tags='bloco')
                y = topo
            if self.vencido(m) and self.entrada >= 1:
                disco(self, cx, y - 10, 4, ALERTA, tags='vencido')
            if not blocos:
                self.create_line(cx - barra/2, base - 1, cx + barra/2, base - 1, fill=EDGE, width=2)
            self.create_text(cx, base + 17, text=self.rotulo(m['mes'], False), font=self.forte if n == ativo else self.fonte,
                             fill=TEXT if n == ativo else MUTED)
