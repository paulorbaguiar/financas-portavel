"""Resumo editorial e linhas de consulta compartilhados entre as três seções."""
import fonte
import math
import time
from datetime import date
import tkinter as tk
import tkinter.font as tkfont
from io import BytesIO
from PIL import Image, ImageDraw, ImageFilter, ImageOps, ImageTk
from acentos import tinta, viva
from icones_compras import foto_grande, validar_icone
from modelo import quando
from identidade_ui import ALERTA, Bolha, Faixa, Parcelinhas, cortar, desenhar_parcelinhas
from material_ui import BG, TEXT, MUTED, EDGE, INSET, contorno, Frame, Button, IconButton, Animacao, texto, fundo, tintas
from movimento import Mola, na_janela, palco, reduzido, surgir_texto, tween, ENTRADA, PADRAO, quartica

ROW_HOVER = '#2d2c29'
ARTE_LADO = 92
ARTE_GIRO = -14


def misturar(cor, destino, proporcao):
    canais = (round(int(cor[i:i+2], 16)*(1-proporcao) + int(destino[i:i+2], 16)*proporcao)
              for i in (1, 3, 5))
    return '#' + ''.join(f'{v:02x}' for v in canais)


MESES_CURTOS = ('jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez')


def data_curta(data, hoje=None):
    """'24/12/2026' em duas leituras: ('24 dez', 'em 2 dias'); longe de hoje, o ano se for outro."""
    if len(data) != 10:
        return data, ''
    hoje = hoje or date.today()
    dia = date(int(data[6:]), int(data[3:5]), int(data[:2]))
    prazo = '' if dia < hoje else quando(dia.isoformat(), hoje).lower()
    return f'{dia.day} {MESES_CURTOS[dia.month-1]}', prazo or (str(dia.year) if dia.year != hoje.year else '')


class Selo(tk.Canvas):
    """Um ponto e a palavra, na tinta da carta. É o sinal de atraso onde a cor já diz outra coisa;
    o peso da linha fica com o botão."""
    def __init__(self, parent, texto, tom, bg):
        medida = tkfont.Font(parent, family=fonte.FAMILIA, size=10, weight='bold')
        largura, altura = medida.measure(texto) + 13, medida.metrics('linespace') + 2
        super().__init__(parent, width=largura, height=altura, bg=bg, bd=0, highlightthickness=0)
        self.texto = texto
        self.create_oval(1, altura/2 - 3, 7, altura/2 + 3, fill=tom.texto, outline='')
        self.create_text(12, altura/2, text=texto, anchor='w', fill=tom.texto, font=medida)
        self.fonte = medida


def escrever_valor(tela, x, y, valor, tamanho, **opcoes):
    """O número em corpo grande e o 'R$' pequeno na mesma linha de base: a quantia, não a moeda, é a notícia."""
    grande = tkfont.Font(tela, family=fonte.SERIFA, size=tamanho)
    tags = opcoes.pop('tags', ())
    if valor.startswith('R$ '):
        miuda = tkfont.Font(tela, family=fonte.SERIFA, size=round(tamanho*.48))
        base = lambda f: (f.metrics('ascent') - f.metrics('descent')) / 2
        tela.create_text(x + 2, y + base(grande) - base(miuda), text='R$', anchor='w', font=miuda, tags=tags, **opcoes)
        x += miuda.measure('R$') + round(tamanho*.24)
    tela.create_text(x, y, text=sem_cifra(valor), anchor='w', font=grande, tags=(*tags, 'valor'), **opcoes)


def sem_cifra(valor):
    return valor.removeprefix('R$ ')


def reticencias(rotulo):
    """Um rótulo que não cabe termina em '…' em vez de ser cortado no meio da letra."""
    inteiro, medida = rotulo.cget('text'), tkfont.Font(rotulo, font=rotulo.cget('font'))

    def ajustar(event):
        rotulo.configure(text=cortar(inteiro, medida, event.width - 4))
    rotulo.bind('<Configure>', ajustar, add='+')


def centavos(valor):
    """Lê o texto de moeda() de volta; outros textos não são animados."""
    corpo = valor[3:] if valor.startswith('R$ ') else ''
    negativo = corpo.startswith('-')
    inteiro, _, fracao = corpo.lstrip('-').partition(',')
    inteiro = inteiro.replace('.', '')
    if not (inteiro.isdigit() and len(fracao) == 2 and fracao.isdigit()):
        return None
    total = int(inteiro)*100 + int(fracao)
    return -total if negativo else total


def contar_valor(box, rotulo, valor, duracao=0.55):
    """O número desliza do último valor exibido com o mesmo rótulo até o atual."""
    root = box._root()
    destino = centavos(valor)
    memoria = root.__dict__.setdefault('_valores_destaque', {})
    origem = memoria.get(rotulo, 0)
    memoria[rotulo] = destino
    if destino is None or origem is None or origem == destino or getattr(root, 'movimento_reduzido', False):
        return
    from modelo import moeda
    formatar = lambda c: moeda(c) if c >= 0 else 'R$ -' + moeda(-c)[3:]
    box.valor_exibido = formatar(origem)
    inicio = [None]

    def quadro():
        box.job_valor = None
        if not box.winfo_exists():
            return
        agora = time.perf_counter()
        if inicio[0] is None:
            inicio[0] = agora
        t = min(1, (agora-inicio[0])/duracao)
        atual = round(origem + (destino-origem)*(1-(1-t)**4))
        box.valor_exibido = formatar(atual) if t < 1 else valor
        box.itemconfigure('valor', text=sem_cifra(box.valor_exibido))
        if t < 1:
            box.job_valor = box.after(16, quadro)

    def iniciar(atraso, ordem=0):
        # Começa quando a página aparece; páginas preparadas por baixo esperam.
        if atraso is None:
            box.valor_exibido = valor
            if box.winfo_exists():
                box.itemconfigure('valor', text=sem_cifra(valor))
            return
        box.job_valor = box.after(40 + round(atraso*1000), quadro)

    def parar(event=None):
        job = getattr(box, 'job_valor', None)
        if job:
            box.after_cancel(job)
    palco(box).entrar(box, iniciar)
    box.bind('<Destroy>', parar, add='+')


def detalhes_em_lista(parent, pares):
    for indice, (rotulo, valor) in enumerate(pares):
        linha = Frame(parent, padding=(0,9))
        linha.pack(fill='x')
        a = texto(linha, rotulo, size=12)
        a.pack(side='left')
        b = texto(linha, valor, size=12)
        b.pack(side='right')
        divisor = tk.Frame(parent, height=1, bg=tintas(fundo(parent)).borda)
        divisor.pack(fill='x')
        entrada_de_linha(linha, (a, b), (), indice, divisor=divisor)


def arte_da_linha(tela, w, h, cor, icone, letra):
    """O ícone da compra (ou a inicial do serviço) grande e inclinado, saindo pela borda da carta."""
    tom = misturar(cor, tintas(cor).texto, .46)
    if letra:
        tela.create_text(44, h/2 + 4, text=letra, fill=tom, angle=ARTE_GIRO % 360,
                         font=(fonte.SERIFA, -96), tags='arte')
    else:
        tela.create_image(42, h/2 + 7, image=foto_grande(tela, icone, ARTE_LADO, tom, giro=ARTE_GIRO), tags='arte')


def vencimento_iso(data):
    return f'{data[6:]}-{data[3:5]}-{data[:2]}'


def cartao_de_linha(linha, cor, raio=18, arte=None):
    """Transforma um tk.Frame numa carta: um canvas por baixo dos filhos (via place,
    sem mexer no grid/pack deles) desenha o retângulo arredondado. Devolve
    `linha.pintar(cor)`, que troca o fundo da carta e de tudo que está nela."""
    fora = str(fundo(linha.master))
    if not (fora.startswith('#') and len(fora) == 7):
        fora = BG
    tela = tk.Canvas(linha, bg=fora, bd=0, highlightthickness=0)
    # O place mede a partir da área interna (já descontado o padx/pady do frame):
    # o canvas recua esse tanto para cobrir a carta inteira.
    px, py = int(str(linha.cget('padx'))), int(str(linha.cget('pady')))
    tela.place(x=-px, y=-py, relwidth=1, relheight=1, width=2*px, height=2*py)
    tk.Misc.lower(tela)
    linha.tela_cartao = tela
    linha.cor_fundo = cor
    linha.cor_cartao = cor
    linha.configure(bg=cor)

    def desenhar(event=None):
        w, h = tela.winfo_width(), tela.winfo_height()
        tela.delete('all')
        if w > 2 and h > 2:
            tela.create_polygon(contorno(0, 0, w, h, raio),
                                fill=linha.cor_fundo, outline='', tags='cartao')
            if arte:
                arte(tela, w, h)
                cantos(tela, w, h, fora, raio)
    tela.bind('<Configure>', desenhar)

    def pintar(nova):
        linha.cor_fundo = nova
        linha.configure(bg=nova)
        tela.itemconfigure('cartao', fill=nova)
        for widget in linha.winfo_children():
            if widget is tela:
                continue
            if isinstance(widget, Button):
                widget.configure(bg=nova)
                if getattr(widget, 'acompanha_carta', False) and hasattr(widget, 'surface_item') and not widget.hover:
                    # O botão de abrir é transparente: acompanha a carta.
                    widget.custom_fill = widget.cor_atual = nova
                    widget.itemconfigure(widget.surface_item, fill=nova, outline=nova)
            else:
                try:
                    widget.configure(bg=nova)
                except tk.TclError:
                    try:
                        widget.configure(background=nova)  # ttk.Label
                    except tk.TclError:
                        pass
    linha.pintar = pintar
    return pintar


def entrada_de_linha(linha, textos, botoes, indice, divisor=None, passo=0.032):
    """Cascata de cima para baixo: a carta acende do fundo, os textos aparecem
    e os botões crescem em pop."""
    def iniciar(atraso, ordem):
        if atraso is None or not na_janela(linha):
            return
        espera = atraso + min(ordem, 16) * passo
        pintar = getattr(linha, 'pintar', None)
        if pintar is not None:
            final = linha.cor_cartao
            fora = str(linha.tela_cartao.cget('bg'))
            pintar(fora)

            def acender(t):
                if linha.winfo_exists() and not getattr(linha, 'realcada', False):
                    pintar(misturar(fora, final, t) if t < 1 else final)
            tween(linha, 0.40, acender, ENTRADA, atraso=espera, imediato=False)
        surgir_texto(textos, atraso=espera, duracao=0.40, curva=ENTRADA)
        for botao in botoes:
            if botao.winfo_exists():
                botao.surgir(espera + 0.06)
        if divisor is not None and divisor.winfo_exists():
            riscar(divisor, espera)
    palco(linha).entrar(linha, iniciar)


def riscar(divisor, atraso):
    """O divisor acende do fundo até a cor da linha (só cor: nada se reorganiza)."""
    cor = str(divisor.cget('bg'))
    base = fundo(divisor.master)
    divisor.configure(bg=base)

    def quadro(t):
        divisor.configure(bg=misturar(base, cor, t) if t < 1 else cor)
    tween(divisor, 0.5, quadro, PADRAO, atraso=atraso, imediato=False)


def cantos(box, w, h, cor_fora=BG, r=22):
    """Tampa o que a decoração vaza pelos cantos arredondados do cartão: a sobra entre
    cada vértice e o arco do contorno. Meio ponto menor, para não roer a borda."""
    arcos = contorno(0, 0, w, h, r - .5)
    parte = len(arcos) // 4
    for n, (vx, vy) in enumerate(((w, 0), (w, h), (0, h), (0, 0))):
        box.create_polygon(vx, vy, *arcos[n*parte:(n+1)*parte], fill=cor_fora, outline='')


def ondas_do_canto(box, w, h, cor, mistura, e):
    """Decoração padrão: arcos que se abrem um a um, como ondas saindo do canto."""
    raios = list(range(45, min(w//3, 330), 14))
    for n, raio in enumerate(raios):
        local = max(0.0, min(1.0, e * 1.8 - n * 0.045))
        if local <= 0:
            continue
        extensao = 88 * quartica(local)
        cor_arco = misturar(cor, mistura, min(1.0, local * 1.4))
        box.create_arc(w-raio*1.3, h-raio*.69, w+raio*1.3, h+raio*.69, start=91 + 88 - extensao,
                       extent=extensao, style='arc', outline=cor_arco)


def bitmap_sombra(largura, altura, cor):
    """Sombra no chão, elíptica e difusa."""
    folga = altura
    alpha = Image.new('L', (largura + 2*folga, altura + 2*folga))
    ImageDraw.Draw(alpha).ellipse((folga, folga, folga + largura, folga + altura), fill=70)
    imagem = Image.new('RGBA', alpha.size, cor)
    imagem.putalpha(alpha.filter(ImageFilter.GaussianBlur(altura * .45)))
    return imagem


def bitmap_logo(dados, lado):
    """A imagem do serviço numa placa neutra de cantos redondos; None se não abrir."""
    k = 2
    placa = Image.new('RGBA', (lado*k, lado*k))
    ImageDraw.Draw(placa).rounded_rectangle((0, 0, lado*k - 1, lado*k - 1), 34*k, fill=INSET)
    try:
        with Image.open(BytesIO(dados)) as original:
            logo = ImageOps.contain(original.convert('RGBA'), (lado*k - 40*k, lado*k - 40*k), Image.Resampling.LANCZOS)
    except (OSError, ValueError):
        return None
    placa.alpha_composite(logo, ((placa.width - logo.width)//2, (placa.height - logo.height)//2))
    return placa.resize((lado, lado), Image.Resampling.LANCZOS)


class Abre(tk.Canvas):
    """Abertura da tela de uma compra, parcela ou assinatura, direto na cor da página:
    o ícone grande flutua ao lado do nome e do valor."""
    BALANCO = 7       # pontos que o ícone sobe e desce
    CICLOS = 3        # voltas até ele repousar; passar o mouse recomeça

    def __init__(self, parent, nome, rotulo, valor, contexto='', icone='', letra='', imagem=None, parcelas=None):
        self.cor = str(fundo(parent))
        super().__init__(parent, bg=self.cor, bd=0, highlightthickness=0, height=1)
        self.tom = tintas(self.cor)
        self.nome, self.rotulo, self.contexto, self.parcelas, self.letra = nome, rotulo, contexto, parcelas, letra
        self.dados = imagem
        try:
            self.icone = validar_icone(icone) or 'package'
        except ValueError:
            self.icone = 'package'
        self.valor_final = self.valor_exibido = valor
        self.entrada = 1.0 if reduzido(self) else 0.0
        self.altura_arte = 0.0
        self.flutuando = None
        self.barra = None  # Medida no primeiro desenho.
        self.pack(fill='x', pady=(0, 14))
        contar_valor(self, rotulo, valor)
        self.bind('<Configure>', self.desenhar)
        self.bind('<Enter>', lambda e: self.flutuar(), add='+')
        palco(self).entrar(self, self.entrar)

    def desenhar(self, event=None):
        w = self.winfo_width()
        if w < 2:
            return
        self.delete('all')
        lado = 200 if w >= 820 else 150
        x = lado + 62
        livre = max(80, w - x - 12)
        for tamanho in (32, 27, 22):
            letra = tkfont.Font(self, family=fonte.SERIFA, size=tamanho)
            if letra.measure(self.nome) <= livre:
                break
        nome = cortar(self.nome, letra, livre * 1.8)
        # Nome longo ganha uma segunda linha e empurra o resto.
        extra = letra.metrics('linespace') if letra.measure(nome) > livre else 0
        h = (248 if self.parcelas else 226) + extra
        if int(self.cget('height')) != h:
            self.configure(height=h)
        cx, cy = lado/2 + 22, h/2 - 12
        self.fotos = [ImageTk.PhotoImage(bitmap_sombra(round(lado*.62), 16, '#000000'), master=self)]
        self.create_image(cx, cy + lado*.5 + 12, image=self.fotos[0], tags='sombra')
        placa = bitmap_logo(self.dados, round(lado*.8)) if self.dados else None
        if placa:
            self.fotos.append(ImageTk.PhotoImage(placa, master=self))
            self.create_image(cx, cy, image=self.fotos[1], tags='icone')
        elif self.letra:
            self.create_text(cx, cy, text=self.letra, fill=self.tom.texto, angle=ARTE_GIRO % 360,
                             font=(fonte.SERIFA, -lado), tags='icone')
        else:
            self.create_image(cx, cy, image=foto_grande(self, self.icone, lado, self.tom.texto, giro=ARTE_GIRO), tags='icone')
        self.altura_arte = 0.0
        self.create_text(x, 40 + extra/2, text=nome, width=livre, anchor='w', font=letra, tags=('texto', 'nome'))
        topo = 40 + extra
        self.create_text(x + 1, topo + 43, text=self.rotulo, anchor='w', font=(fonte.FAMILIA, 13), tags='suave')
        escrever_valor(self, x - 1, topo + 84, self.valor_exibido, 42, tags=('texto',))
        if self.contexto:
            medida = tkfont.Font(self, family=fonte.FAMILIA, size=12)
            self.create_text(x + 1, topo + 128, text=cortar(self.contexto, medida, livre), anchor='w', font=medida, tags='suave')
        self.barra = (x, topo + 152, min(livre, 520))
        self.acender()

    def acender(self):
        e = self.entrada
        self.itemconfigure('texto', fill=misturar(self.cor, self.tom.texto, min(1.0, e * 2.2)))
        self.itemconfigure('suave', fill=misturar(self.cor, self.tom.suave, max(0.0, min(1.0, e * 2.2 - .35))))
        if self.parcelas and self.barra:
            pagas, total = self.parcelas
            self.delete('parcelinhas')
            x, y, largura = self.barra
            desenhar_parcelinhas(self, x, y, largura, 7, pagas * quartica(max(0.0, min(1.0, e * 1.4 - .2))), total,
                                 self.tom.texto, self.tom.borda)

    def erguer(self, altura):
        """Move o ícone; a sombra fica no chão."""
        if self.find_withtag('icone'):
            self.move('icone', 0, self.altura_arte - altura)
            self.altura_arte = altura

    def entrar(self, atraso, ordem=0):
        def aplicar(t):
            self.entrada = t
            self.acender()
            self.erguer(-34 * (1 - quartica(min(1.0, t * 1.5))))
        if atraso is None:
            aplicar(1.0)
            return
        tween(self, 0.9, aplicar, lambda t: t, atraso=atraso, ao_fim=self.flutuar)

    def flutuar(self):
        if self.flutuando or self.entrada < 1 or reduzido(self):
            return
        def quadro(t):
            # A amplitude nasce e morre em zero: sem tranco ao começar nem ao repousar.
            self.erguer(self.BALANCO * math.sin(math.pi * t) ** .6 * math.sin(2 * math.pi * self.CICLOS * t))
        def fim():
            self.flutuando = None
        self.flutuando = tween(self, 3.2 * self.CICLOS, quadro, lambda t: t, ao_fim=fim)


def proxima_parcela(parent, titulo, detalhe, valor, vencida, pagar, abrir):
    """O próximo passo da compra, com a única ação forte da página."""
    cor = tintas(str(fundo(parent))).botao
    tom = tintas(cor)
    linha = tk.Frame(parent, bg=cor, padx=20, pady=12)
    linha.surface_color = cor
    cartao_de_linha(linha, cor)
    linha.pack(fill='x', pady=(0, 10))
    linha.columnconfigure(0, weight=1)
    nome = tk.Label(linha, text=titulo, bg=cor, fg=tom.texto, anchor='w', font=(fonte.FAMILIA, 14, 'bold'))
    nome.grid(row=0, column=0, sticky='w')
    if vencida:
        Selo(linha, detalhe, tom, cor).grid(row=1, column=0, sticky='w', pady=(2, 0))
    else:
        tk.Label(linha, text=detalhe, bg=cor, fg=tom.texto, anchor='w').grid(row=1, column=0, sticky='w')
    quantia = tk.Label(linha, text=valor, bg=cor, fg=tom.texto, font=(fonte.FAMILIA, 16, 'bold'))
    quantia.grid(row=0, column=1, rowspan=2, padx=14)
    linha.pagar = Button(linha, 'Pagar parcela', pagar, icon='check', primary=True, so_texto=True)
    linha.pagar.grid(row=0, column=2, rowspan=2)
    for widget in linha.winfo_children():
        if widget is not linha.pagar:
            widget.configure(cursor='hand2')
            widget.bind('<Button-1>', lambda event: abrir())
    rotulos = [w for w in linha.winfo_children() if isinstance(w, tk.Label)]
    entrada_de_linha(linha, rotulos, (linha.pagar,), 2)
    return linha


def destaque(parent, rotulo, valor, contexto='', cor='#373633', composicao=(), notas=()):
    """Cartão de resumo das telas que somam várias compras.

    `composicao`: de que compras o valor é feito, numa faixa (ver identidade_ui.Faixa).
    `notas`: pares (texto, é alerta) à direita, com o que o valor principal não soma."""
    medida_nota = tkfont.Font(parent, family=fonte.FAMILIA, size=12)
    ink = TEXT if tinta(cor) == '#ffffff' else tinta(cor)
    altura = 100 if not contexto else 146
    box = tk.Canvas(parent, bg=BG, bd=0, highlightthickness=0)
    box.legenda = contexto

    def apontar(item):
        box.legenda = f"{item['nome']}  ·  {item['detalhe']}" if item else contexto
        box.itemconfigure('legenda', text=box.legenda)
    faixa = Faixa(box, composicao, apontar) if composicao else None
    if faixa and faixa.itens:
        altura += Faixa.ALTURA + 8
    else:
        faixa = None
    box.faixa = faixa
    box.configure(height=altura)
    box.pack(fill='x', pady=(2, 16))
    box.valor_final = valor
    box.valor_exibido = valor
    box.entrada = 0.0 if not getattr(box._root(), 'movimento_reduzido', False) else 1.0
    box.tamanho = None
    contar_valor(box, rotulo, valor)

    def desenhar(event=None):
        if event is not None:
            box.tamanho = (event.width, event.height)
        if not box.tamanho:
            return
        w, h = box.tamanho
        e = box.entrada
        box.delete('all')
        box.create_polygon(contorno(0, 0, w, h, 22), fill=cor, outline='')
        mistura = misturar(cor, ink, .09)
        ondas_do_canto(box, w, h, cor, mistura, e)
        cantos(box, w, h)
        texto_cor = misturar(cor, ink, min(1.0, e * 2.2))
        box.create_text(24, 25, text=rotulo, fill=texto_cor, anchor='w', font=(fonte.FAMILIA, 13))
        escrever_valor(box, 22, 66, box.valor_exibido, 36, fill=texto_cor)
        if contexto:
            box.create_text(24, 108, text=box.legenda, fill=misturar(cor, ink, max(0.0, min(1.0, e * 2.2 - .35))),
                            anchor='w', font=(fonte.FAMILIA, 12), tags='legenda')
        for n, (nota, alerta) in enumerate(notas):
            box.create_text(w - 24, 25 + n * 24, text=nota, anchor='e', font=medida_nota, tags='nota',
                            fill=misturar(cor, ALERTA if alerta else MUTED, min(1.0, e * 2.2)))
        if faixa:
            faixa.desenhar(16, h - Faixa.ALTURA - 16, w - 32, cor, e)
    box.bind('<Configure>', desenhar)

    def entrar(atraso, ordem=0):
        def aplicar(t):
            box.entrada = t
            desenhar()
        if atraso is None:
            aplicar(1.0)
            return
        tween(box, 0.9, aplicar, lambda t: t, atraso=atraso)
    palco(box).entrar(box, entrar)
    return box


class Lista(Frame):
    """Linhas de consulta. Com `cartas=True` (telas de compras parceladas e de
    assinaturas) cada linha é uma carta separada, no estilo do modo cartão;
    sem isso, é a tabela com divisórias."""
    RESPIRO = 8

    def __init__(self, parent, compras=False, cartas=False):
        super().__init__(parent)
        self.itens = {}
        self.compras = compras
        self.cartas = cartas
        self.coluna_data = 1 if cartas else 0
        self.nivel = 0
        self.cabecalho = None
        self.pack(fill='x')
        self.bind('<Configure>', self.adaptar)

    # Larguras em que cada coluna secundária sai da linha para o nome respirar.
    # (largura mínima, coluna): total, saldo e, por último, a data.
    # A data é a coluna 0 na tabela e a 1 nas cartas, onde a 0 é a arte.
    CORTES = ((900, 4), (720, 5), (600, 'data'))

    def adaptar(self, event):
        """Janela estreita: esconde as colunas secundárias; o detalhe continua a um clique."""
        nivel = sum(event.width < corte for corte, _ in self.CORTES)
        if nivel != self.nivel:
            self.nivel = nivel
            for linha in (self.cabecalho, *self.itens.values()):
                if linha is not None:
                    self.ajustar_colunas(linha)

    def ajustar_colunas(self, linha):
        data = self.coluna_data
        fora = {data if coluna == 'data' else coluna for _, coluna in self.CORTES[:self.nivel]}
        if not self.compras:
            fora &= {data}  # Só a lista de compras tem total e saldo.
        colunas = getattr(linha, 'colunas', None)
        if colunas is None:
            colunas = linha.colunas = {}
            for widget in linha.winfo_children():
                if widget.winfo_manager() == 'grid':
                    coluna = int(widget.grid_info()['column'])
                    if coluna == data or self.compras and coluna in (4, 5):
                        colunas.setdefault(coluna, []).append(widget)
        for coluna, widgets in colunas.items():
            if coluna in fora:
                for widget in widgets:
                    widget.grid_remove()
            else:
                for widget in widgets:
                    widget.grid()
            if self.compras:
                linha.columnconfigure(coluna, minsize=0 if coluna in fora else 100 if coluna == data else 114)
        if hasattr(linha, 'nota') and linha.data_curta:
            # Sem espaço, fica o essencial da nota: o andamento ('4 de 12 pagas').
            nota = linha.subtitulo.split(' · ')[0] if self.compras and self.nivel else linha.subtitulo
            if linha.selo and self.nivel > 1:
                nota = ''  # O selo ocupa o lugar; os traços continuam dizendo o andamento.
            linha.nota.configure(text=' · '.join(filter(None, (linha.data_curta, nota))) if data in fora else nota)

    def colunas_compra(self, linha):
        for coluna, largura in enumerate((*((84, 100) if self.cartas else (100, 56)), 0, 114, 114, 114, 86, 44)):
            linha.columnconfigure(coluna, minsize=largura, weight=int(coluna==2))

    def cabecalho_compras(self):
        cabecalho=self.cabecalho=tk.Frame(self,bg=BG,padx=14 if self.cartas else 8)
        cabecalho.pack(fill='x',pady=(8,6))
        self.colunas_compra(cabecalho)
        for coluna, titulo in ((self.coluna_data,'Vencimento'),(2,'Compra'),(3,'Parcela'),(4,'Total'),(5,'Saldo')):
            lado='w' if coluna<3 else 'e'
            tk.Label(cabecalho,text=titulo,bg=BG,fg=MUTED,anchor=lado).grid(row=0,column=coluna,sticky=lado,padx=4 if coluna!=2 or not self.cartas else 0)

    def linha(self, chave, nome, subtitulo, data, valor, accent, icone, abrir, pagar=None, *, total_compra='', saldo='',
              letra='', parcelas=None, atrasada=False):
        if not self.cartas:
            return self.linha_de_tabela(chave, nome, subtitulo, data, valor, accent, icone, abrir, pagar,
                                        total_compra=total_compra, saldo=saldo, letra=letra, atrasada=atrasada)
        if self.compras and not self.itens:
            self.cabecalho_compras()
        linha = tk.Frame(self, bg=BG, pady=12, padx=14)
        cor = viva(accent)
        tom = tintas(cor)
        cartao_de_linha(linha, cor, arte=lambda tela, w, h: arte_da_linha(tela, w, h, cor, icone, letra))
        if self.compras:
            self.colunas_compra(linha)
        linha.pack(fill='x', pady=(0, self.RESPIRO))
        self.itens[chave] = linha
        linha.columnconfigure(0, minsize=84)
        linha.columnconfigure(2, weight=1)
        dia_curto, prazo = data_curta(data)
        dia = tk.Label(linha, text=dia_curto, width=0 if self.compras else 9, anchor='w', bg=cor,
                       fg=tom.texto, font=(fonte.FAMILIA, 12, 'bold' if atrasada else 'normal'))
        dia.grid(row=0, column=1, rowspan=1 if prazo else 3, sticky='w', padx=4)
        espera = tk.Label(linha, text=prazo, anchor='w', bg=cor, fg=tom.suave)
        if prazo:
            espera.grid(row=1, column=1, sticky='w', padx=4)
        titulo = tk.Label(linha, text=nome, anchor='w', width=1, bg=cor, fg=tom.texto, font=(fonte.FAMILIA, 14, 'bold'))
        titulo.grid(row=0, column=2, sticky='ew')
        reticencias(titulo)
        # Um tom de alerta se perderia sobre a cor da compra: o atraso vai num selo escuro.
        linha.selo = Selo(linha, quando(vencimento_iso(data)), tom, cor) if atrasada else None
        if linha.selo:
            linha.selo.grid(row=1, column=2, sticky='w', pady=(1, 0))
        nota = tk.Label(linha, text=subtitulo, anchor='w', bg=cor, fg=tom.suave)
        nota.grid(row=1, column=2, sticky='w', padx=(int(linha.selo['width']) + 6 if linha.selo else 0, 0))
        linha.nota, linha.subtitulo, linha.data_curta = nota, subtitulo, dia_curto
        total = tk.Label(linha, text=valor, anchor='e', fg=tom.texto, bg=cor, font=(fonte.FAMILIA, 14, 'bold'))
        total.grid(row=0, column=3, rowspan=3, sticky='e', padx=4)
        clicaveis=[linha, linha.tela_cartao, dia, espera, titulo, nota, total] + ([linha.selo] if linha.selo else [])
        if parcelas:
            tracos = Parcelinhas(linha, chave, *parcelas, tom.texto, cor, tom.borda)
            tracos.grid(row=2, column=2, sticky='ew', pady=(5, 0))
            clicaveis.append(tracos)
        if self.compras:
            for coluna, quantia in ((4,total_compra),(5,saldo)):
                detalhe=tk.Label(linha,text=quantia,fg=tom.suave,bg=cor,anchor='e')
                detalhe.grid(row=0,column=coluna,rowspan=3,sticky='e',padx=4)
                clicaveis.append(detalhe)
        botoes = []
        if pagar:
            # Só o que venceu pede ação agora; nas outras o botão existe sem disputar atenção.
            botao_pagar = Button(linha, 'Pagar', pagar, icon='check', width=78, primary=atrasada, contornado=not atrasada, so_texto=True)
            botao_pagar.grid(row=0, column=6, rowspan=3)
            botoes.append(botao_pagar)
        linha.abrir=IconButton(linha, 'Abrir '+nome, abrir, 'next', width=44, fill=cor, hover_color=tom.realce)
        linha.abrir.acompanha_carta = True
        linha.abrir.grid(row=0, column=7 if self.compras else 4, rowspan=3)
        botoes.append(linha.abrir)
        for widget in clicaveis:
            widget.configure(cursor='hand2')
            widget.bind('<Button-1>', lambda event: abrir())
        realce_de_linha(linha)
        textos = [w for w in clicaveis if isinstance(w, tk.Label)]
        entrada_de_linha(linha, textos, botoes, len(self.itens) - 1)
        if self.nivel:
            self.ajustar_colunas(linha)


    def linha_de_tabela(self, chave, nome, subtitulo, data, valor, accent, icone, abrir, pagar=None, *, total_compra='', saldo='',
              letra='', parcelas=None, atrasada=False):
        if self.compras and not self.itens:
            self.cabecalho_compras()
        linha = tk.Frame(self, bg=BG, pady=8, padx=8)
        if self.compras:
            self.colunas_compra(linha)
        linha.pack(fill='x')
        self.itens[chave] = linha
        linha.columnconfigure(2, weight=1)
        dia = tk.Label(linha, text=data, width=0 if self.compras else 12, anchor='w', bg=BG, fg=ALERTA if atrasada else MUTED)
        dia.grid(row=0, column=0, rowspan=3,sticky='w',padx=4)
        marca = Bolha(linha, viva(accent), icone, letra, 36, BG)
        marca.grid(row=0, column=1, rowspan=3, padx=(0, 14))
        titulo = tk.Label(linha, text=nome, anchor='w', width=1, bg=BG, fg=TEXT, font=(fonte.FAMILIA, 14, 'bold'))
        titulo.grid(row=0, column=2, sticky='ew')
        nota = tk.Label(linha, text=subtitulo, anchor='w', bg=BG, fg=ALERTA if atrasada else MUTED)
        nota.grid(row=1, column=2, sticky='w')
        linha.nota, linha.subtitulo, linha.data_curta, linha.selo = nota, subtitulo, data, None
        reticencias(titulo)
        total = tk.Label(linha, text=valor, anchor='e', fg=TEXT, bg=BG, font=(fonte.FAMILIA, 14, 'bold'))
        total.grid(row=0, column=3, rowspan=3, sticky='e', padx=4)
        clicaveis=[linha, dia, marca, titulo, nota, total]
        if self.compras:
            for coluna, quantia in ((4,total_compra),(5,saldo)):
                detalhe=tk.Label(linha,text=quantia,fg=MUTED,bg=BG,anchor='e')
                detalhe.grid(row=0,column=coluna,rowspan=3,sticky='e',padx=4)
                clicaveis.append(detalhe)
        botoes = []
        if pagar:
            botao_pagar = Button(linha, 'Pagar', pagar, icon='check',width=80)
            botao_pagar.grid(row=0, column=6, rowspan=3)
            botoes.append(botao_pagar)
        linha.abrir=IconButton(linha, 'Abrir '+nome, abrir, 'next', width=44, fill=BG, hover_color=EDGE)
        linha.abrir.grid(row=0, column=7 if self.compras else 4, rowspan=3)
        botoes.append(linha.abrir)
        for widget in clicaveis:
            widget.configure(cursor='hand2')
            widget.bind('<Button-1>', lambda event: abrir())
        realce_de_tabela(linha, clicaveis)
        divisor = tk.Frame(self, bg=EDGE, height=1)
        divisor.pack(fill='x')
        textos = [w for w in clicaveis if isinstance(w, tk.Label)]
        entrada_de_linha(linha, textos, botoes, len(self.itens) - 1, divisor=divisor)
        if self.nivel:
            self.ajustar_colunas(linha)


def realce_de_linha(linha, fundos=None):
    """A carta inteira clareia ao passar o mouse, com um fade curto de cor."""
    movimento = Animacao(linha)
    linha.realcada = False
    base = linha.cor_cartao
    acesa = misturar(base, tintas(base).realce, .2)
    andado = [0.0]

    def deslocar(dx):
        # O ícone sai um pouco mais da borda, na direção de quem vai abrir a compra.
        linha.tela_cartao.move('arte', dx - andado[0], 0)
        andado[0] = dx
    mola = Mola(linha, 0.0, deslocar, rigidez=260, atrito=17)
    linha.tela_cartao.bind('<Configure>', lambda e: andado.__setitem__(0, 0.0), add='+')

    def animar(ativo):
        if ativo == linha.realcada:
            return
        linha.realcada = ativo
        origem = linha.cor_fundo
        alvo = acesa if ativo else base
        movimento.iniciar(lambda t: linha.pintar(misturar(origem, alvo, t) if t < 1 else alvo),
                          0.14 if ativo else 0.22)
        mola.ir(7.0 if ativo else 0.0)
        # A seta de abrir anda um pouco para a direita, convidando ao clique.
        if hasattr(linha, 'abrir') and linha.abrir.winfo_exists():
            linha.abrir.empurrar(5 if ativo else 0)

    def entrou(event=None):
        animar(True)

    def saiu(event=None):
        # Passar para um filho também gera <Leave>; confirma onde o ponteiro está.
        def conferir():
            if not linha.winfo_exists():
                return
            x, y = linha.winfo_pointerxy()
            alvo = linha.winfo_containing(x, y)
            dentro = alvo is not None and (alvo is linha or str(alvo).startswith(str(linha)+'.'))
            animar(dentro)
        linha.after(12, conferir)

    for widget in (linha, *linha.winfo_children()):
        widget.bind('<Enter>', entrou, add='+')
        widget.bind('<Leave>', saiu, add='+')


def realce_de_tabela(linha, fundos):
    """A linha inteira acende ao passar o mouse, com um fade curto de cor."""
    movimento = Animacao(linha)
    linha.cor_fundo = BG
    linha.realcada = False
    botoes = [w for w in linha.winfo_children() if isinstance(w, Button)]

    def pintar(cor):
        linha.cor_fundo = cor
        for widget in fundos:
            widget.configure(bg=cor)
        for botao in botoes:
            botao.configure(bg=cor)
            if botao.custom_fill is not None and hasattr(botao, 'surface_item') and not botao.hover:
                # O botão de abrir é transparente: acompanha a linha.
                botao.custom_fill = botao.cor_atual = cor
                botao.itemconfigure(botao.surface_item, fill=cor, outline=cor)

    def animar(ativo):
        if ativo == linha.realcada:
            return
        linha.realcada = ativo
        origem = [int(linha.cor_fundo[i:i+2], 16) for i in (1, 3, 5)]
        alvo = ROW_HOVER if ativo else BG
        destino = [int(alvo[i:i+2], 16) for i in (1, 3, 5)]
        movimento.iniciar(lambda t: pintar('#'+''.join(
            f'{round(a+(b-a)*t):02x}' for a, b in zip(origem, destino))), 0.14 if ativo else 0.22)
        # A seta de abrir anda um pouco para a direita, convidando ao clique.
        if hasattr(linha, 'abrir') and linha.abrir.winfo_exists():
            linha.abrir.empurrar(5 if ativo else 0)

    def entrou(event=None):
        animar(True)

    def saiu(event=None):
        # Passar para um filho também gera <Leave>; confirma onde o ponteiro está.
        def conferir():
            if not linha.winfo_exists():
                return
            x, y = linha.winfo_pointerxy()
            alvo = linha.winfo_containing(x, y)
            dentro = alvo is not None and (alvo is linha or str(alvo).startswith(str(linha)+'.'))
            animar(dentro)
        linha.after(12, conferir)

    for widget in (linha, *linha.winfo_children()):
        widget.bind('<Enter>', entrou, add='+')
        widget.bind('<Leave>', saiu, add='+')
