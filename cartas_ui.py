"""Cartas fixas com informações financeiras, progresso e título em letreiro."""
from functools import lru_cache
import tkinter as tk
from PIL import Image, ImageDraw, ImageTk
from material_ui import Panel, Button, IconButton, Letreiro, INSET
from acentos import tons, tinta
from icones_compras import foto
from modelo import moeda


@lru_cache(maxsize=32)
def papel_carta(base,detalhe,fundo):
    """Degradê da mesma família, sem contorno e com cantos suavizados."""
    w,h=CartaCompra.LARGURA,CartaCompra.ALTURA
    inicio=tuple(int(base[i:i+2],16) for i in (1,3,5))
    acento=tuple(int(detalhe[i:i+2],16) for i in (1,3,5))
    final=tuple(round(a+(b-a)*.22) for a,b in zip(inicio,acento))
    faixa=Image.new('RGB',(1,h*2))
    for y in range(h*2):
        t=max(0,min(1,(y-16)/(h*2-32)))
        faixa.putpixel((0,y),tuple(round(a+(b-a)*t) for a,b in zip(inicio,final)))
    gradiente=faixa.resize((w*2,h*2))
    mascara=Image.new('L',gradiente.size)
    ImageDraw.Draw(mascara).rounded_rectangle((16,16,w*2-17,h*2-17),44,fill=255)
    papel=Image.new('RGB',gradiente.size,fundo)
    papel.paste(gradiente,(0,0),mascara)
    return papel.resize((w,h),Image.Resampling.LANCZOS)


def foto_papel(widget, base, detalhe, fundo, recorte=None):
    # As medidas das cartas e dos botões são fixas. A mesma cor reutiliza a
    # mesma imagem Tk em todas as compras, inclusive nas telas em cache.
    root = widget._root()
    if not hasattr(root, '_papeis_compras'):
        root._papeis_compras = {}
    chave = (base, detalhe, fundo, recorte)
    if chave not in root._papeis_compras:
        papel = papel_carta(base, detalhe, fundo)
        if recorte:
            papel = papel.crop(recorte)
        root._papeis_compras[chave] = ImageTk.PhotoImage(papel, master=root)
    return root._papeis_compras[chave]


class CartaCompra(Panel):
    LARGURA = 336
    ALTURA = 480

    def __init__(self, parent, compra, resumo, parcelas, abrir, pagar):
        self.base, self.detalhe = tons(compra['accent'])
        self.quitada = not compra['cancelada'] and not resumo['faltam']
        if self.quitada:
            self.base, self.detalhe = '#e2e2e2', '#858585'
        self.ink = tinta(self.base)
        super().__init__(parent, padding=16, color=self.base, width=self.LARGURA, height=self.ALTURA)
        self.foto = foto_papel(self, self.base, self.detalhe, self.outer_color)
        self.create_image(0, 0, anchor='nw', image=self.foto, tags='surface')
        self.tag_lower('surface')
        self.conteudo = tk.Canvas(self.body, bg=self.base, highlightthickness=0, bd=0)
        self.conteudo.place(x=0, y=0, relwidth=1, relheight=1)
        self.conteudo.create_image(-self.padding, -self.padding, anchor='nw', image=self.foto)

        self.titulo = Letreiro(self.conteudo, compra['descricao'].upper(), size=22,
                               color=self.ink, family='Impact', bold=False)
        self.titulo.place(x=0, y=0, width=288, height=44)
        self.titulo_item = self.titulo.item
        self.fonte = self.titulo.font
        papel_titulo = self.titulo.create_image(-self.padding, -self.padding, anchor='nw', image=self.foto)
        self.titulo.tag_lower(papel_titulo)

        pendentes = (p for p in parcelas if not p['data_pagamento'])
        proxima = None if compra['cancelada'] else min(
            pendentes, key=lambda p: (p['vencimento'], p['numero']), default=None)
        self.valor_parcela = proxima['valor'] if proxima else None
        if proxima:
            data = proxima['vencimento']
            texto_parcela = 'Parcela: ' + moeda(self.valor_parcela)
            vencimento = f'Próximo vencimento: {data[8:]}/{data[5:7]}/{data[:4]}'
        elif compra['cancelada']:
            texto_parcela, vencimento = 'Compra cancelada', 'Cancelada'
        else:
            texto_parcela, vencimento = 'Todas as parcelas pagas', 'Compra quitada'

        campos = (
            ('valor', 64, moeda(compra['valor_total']), 20, 'bold'),
            ('parcela', 98, texto_parcela, 11, 'bold'),
            ('saldo', 261, 'Saldo restante: ' + moeda(resumo['saldo']), 11, 'normal'),
            ('estado', 312, f'{resumo["quitadas"]} de {compra["quantidade"]} parcelas quitadas', 10, 'normal'),
            ('vencimento', 342, vencimento, 10, 'normal'),
        )
        for nome, y, valor, tamanho, peso in campos:
            self.conteudo.create_text(144, y, text=valor, fill=self.ink,
                                      font=('Segoe UI', tamanho, peso), tags=nome)
        self.icone = foto(self, compra['icone'], 112, self.detalhe)
        self.conteudo.create_image(144, 179, image=self.icone, tags='ilustracao')
        self.fracao = resumo['quitadas'] / compra['quantidade']
        self.conteudo.create_line(4, 286, 284, 286, fill=INSET, width=8, capstyle=tk.ROUND)
        if self.fracao:
            largura = max(1, round(288 * self.fracao))
            if largura <= 8:
                self.conteudo.create_oval(0, 282, largura, 290, fill=self.detalhe, outline='')
            else:
                self.conteudo.create_line(4, 286, largura-4, 286, fill=self.detalhe, width=8, capstyle=tk.ROUND)
        self.criar_acoes(abrir, pagar if proxima else None)

    def criar_acoes(self, abrir, pagar):
        cor_botao = tinta(self.detalhe)
        canais = [int(self.detalhe[i:i+2], 16) for i in (1, 3, 5)]
        hover = '#' + ''.join(f'{round(v*.88 if cor_botao=="#ffffff" else v+(255-v)*.15):02x}' for v in canais)
        estilo = dict(fill=self.detalhe, ink=cor_botao, hover_color=hover, pill=True)
        self.acoes = tk.Canvas(self.conteudo, bg=self.base, highlightthickness=0, bd=0)
        self.abrir = IconButton(self.acoes, 'Ver compra', abrir, 'next', width=48, **estilo)
        botoes = [self.abrir]
        if pagar:
            self.pagar = Button(self.acoes, 'Pagar parcela', pagar, width=166, icon='check', **estilo)
            botoes.append(self.pagar)

        largura = sum(botao.winfo_reqwidth() + 10 for botao in botoes)
        altura = self.abrir.winfo_reqheight()
        x, y = (self.LARGURA - largura) // 2, self.padding + 369
        self.acoes.place(relx=.5, y=369, anchor='n', width=largura, height=altura)
        self.acoes.create_image(-x, -y, anchor='nw', image=self.foto)
        for botao in botoes:
            w = botao.winfo_reqwidth()
            recorte = (x+5, y, x+5+w, y+altura)
            botao.background_image = foto_papel(self, self.base, self.detalhe, self.outer_color, recorte)
            botao.pack(side='left', padx=5)
            x += w + 10

    def render(self):
        # O conteúdo já está pintado nas coordenadas finais antes de mapear a carta.
        self.render_job = None
        self.last_size = (self.winfo_width(), self.winfo_height())

    def fit(self, event=None):
        # A grade muda, mas as medidas das cartas permanecem constantes.
        pass
