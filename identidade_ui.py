"""A cor e o ícone de cada compra como linguagem: bolha, parcelinhas, faixa e histórico.

A mesma compra tem a mesma cor em todos os lugares (`acentos.viva`), e nunca só
a cor: a bolha leva o ícone, a faixa leva ícone e nome, o histórico diz os nomes
ao passar o mouse.
"""
import fonte
from datetime import date
import tkinter as tk
import tkinter.font as tkfont
from acentos import tinta, viva
from icones_compras import foto
from material_ui import BG, TEXT, MUTED, EDGE, SURFACE, contorno, fundo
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
        self.create_oval(1, 1, lado - 1, lado - 1, fill=cor, outline='')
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
        canvas.create_polygon(contorno(inicio, y, inicio + largo, y + altura, altura / 2),
                              fill=apagada, outline='', tags=tags)
        if cheio * largo >= 1:
            canvas.create_polygon(contorno(inicio, y, inicio + largo * cheio, y + altura, altura / 2),
                                  fill=cor, outline='', tags=tags)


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


class Faixa:
    """Composição do valor de um card de resumo: um bloco por compra, proporcional ao valor.

    itens: dicts com nome, valor, detalhe, cor, icone ou letra, paga (opcional) e abrir.
    Vive dentro do canvas do card; `ao_apontar(item ou None)` troca a legenda dele.
    """
    ALTURA = 44
    MAXIMO = 9

    def __init__(self, canvas, itens, ao_apontar):
        self.canvas, self.ao_apontar = canvas, ao_apontar
        itens = sorted((i for i in itens if i['valor'] > 0), key=lambda i: (bool(i.get('paga')), -i['valor']))
        if len(itens) > self.MAXIMO:
            resto = itens[self.MAXIMO - 1:]
            itens = itens[:self.MAXIMO - 1] + [dict(nome=f'Outras {len(resto)}', cor=OUTRAS, letra='+',
                valor=sum(i['valor'] for i in resto), detalhe='somadas', abrir=None)]
        self.itens = itens
        self.sobre = None
        self.areas = []
        self.fonte = tkfont.Font(canvas, family=fonte.FAMILIA, size=-13, weight='bold')
        canvas.bind('<Motion>', lambda e: self.apontar(self.em(e.x, e.y)), add='+')
        canvas.bind('<Leave>', lambda e: self.apontar(None), add='+')
        canvas.bind('<Button-1>', self.clicar, add='+')

    def larguras(self, disponivel, vao=3, minimo=12):
        """Proporcionais ao valor, com um mínimo clicável para as menores."""
        livre = disponivel - vao * (len(self.itens) - 1)
        total = sum(i['valor'] for i in self.itens)
        minimo = min(minimo, livre / len(self.itens))
        fixas = set()
        while True:
            soma = sum(i['valor'] for n, i in enumerate(self.itens) if n not in fixas)
            sobra = livre - minimo * len(fixas)
            novas = {n for n, i in enumerate(self.itens) if n not in fixas and sobra * i['valor'] / soma < minimo}
            if not novas:
                break
            fixas |= novas
        return [minimo if n in fixas else sobra * i['valor'] / soma for n, i in enumerate(self.itens)] if total else []

    def desenhar(self, x, y, largura, cor_card, entrada):
        c = self.canvas
        self.areas = []
        if not self.itens or largura < 40:
            return
        self.geometria = (x, y, largura, cor_card, entrada)
        for n, (item, largo) in enumerate(zip(self.itens, self.larguras(largura))):
            local = quartica(max(0.0, min(1.0, entrada * 1.7 - n * .07)))
            x2 = x + largo
            self.areas.append((x, x2, y, item))
            if local > 0:
                cor = item['cor']
                if item.get('paga'):
                    cor = misturar(cor, cor_card, .68)
                if n == self.sobre:
                    cor = misturar(cor, '#ffffff', .22)
                ink = tinta(cor)
                alto = self.ALTURA * local
                topo = y + self.ALTURA - alto
                c.create_polygon(contorno(x, topo, x2, y + self.ALTURA, 10),
                                 fill=cor, outline='', tags='faixa')
                if local > .6 and largo >= 30:
                    meio = topo + alto / 2
                    com_nome = largo >= 84
                    cx = x + 22 if com_nome else x + largo / 2
                    if item.get('letra'):
                        c.create_text(cx, meio, text=item['letra'], fill=ink, font=(fonte.SERIFA, -21), tags='faixa')
                    else:
                        c.create_image(cx, meio, image=foto(c, item.get('icone', ''), 22, ink), tags='faixa')
                    if com_nome:
                        c.create_text(x + 40, meio, anchor='w', fill=ink, font=self.fonte, tags='faixa',
                                      text=cortar(item['nome'], self.fonte, largo - 50))
            x = x2 + 3

    def em(self, x, y):
        return next((n for n, (x1, x2, topo, _) in enumerate(self.areas)
                     if x1 <= x <= x2 and topo <= y <= topo + self.ALTURA), None)

    def apontar(self, indice):
        if indice == self.sobre:
            return
        self.sobre = indice
        item = self.itens[indice] if indice is not None else None
        self.canvas.configure(cursor='hand2' if item and item.get('abrir') else '')
        self.canvas.delete('faixa')
        self.desenhar(*self.geometria)
        self.ao_apontar(item)

    def clicar(self, event):
        indice = self.em(event.x, event.y)
        if indice is not None and self.itens[indice].get('abrir'):
            self.itens[indice]['abrir']()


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
                self.create_polygon(contorno(lx, 8, lx + 12, 20, 3), fill=cor, outline=OUTRAS)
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
                self.create_polygon(contorno(cx - passo/2 + 3, 34, cx + passo/2 - 3, self.ALTURA - 2, 14),
                                    fill=SURFACE if n == self.escolhido else misturar(BG, SURFACE, .6),
                                    outline='')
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
                    self.create_polygon(contorno(cx - barra/2, topo, cx + barra/2, max(topo + 1, y - 2),
                                                 5 if i == len(blocos) - 1 else 2),
                                        fill=cor, outline=misturar(misturar(parte['cor'], TEXT, .30), BG, .30) if aberta and alto >= 7 else '', tags='bloco')
                y = topo
            if self.vencido(m) and self.entrada >= 1:
                self.create_oval(cx - 4, y - 14, cx + 4, y - 6, fill=ALERTA, outline='', tags='vencido')
            if not blocos:
                self.create_line(cx - barra/2, base - 1, cx + barra/2, base - 1, fill=EDGE, width=2)
            self.create_text(cx, base + 17, text=self.rotulo(m['mes'], False), font=self.forte if n == ativo else self.fonte,
                             fill=TEXT if n == ativo else MUTED)
