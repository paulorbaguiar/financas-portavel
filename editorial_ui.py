"""Resumo editorial e linhas de consulta compartilhados entre as três seções."""
import fonte
import time
import tkinter as tk
from acentos import CORES, tinta
from icones_compras import foto, foto_grande, validar_icone
from material_ui import BG, TEXT, MUTED, EDGE, Frame, Button, IconButton, Animacao, texto, fundo
from movimento import palco, surgir_texto, tween, ENTRADA, PADRAO, quartica

CARTAO = '#2e2d2b'


def misturar(cor, destino, proporcao):
    canais = (round(int(cor[i:i+2], 16)*(1-proporcao) + int(destino[i:i+2], 16)*proporcao)
              for i in (1, 3, 5))
    return '#' + ''.join(f'{v:02x}' for v in canais)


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
        box.itemconfigure('valor', text=box.valor_exibido)
        if t < 1:
            box.job_valor = box.after(16, quadro)

    def iniciar(atraso, ordem=0):
        # Começa quando a página aparece; páginas preparadas por baixo esperam.
        if atraso is None:
            box.valor_exibido = valor
            if box.winfo_exists():
                box.itemconfigure('valor', text=valor)
            return
        box.job_valor = box.after(40 + round(atraso*1000), quadro)

    def parar(event=None):
        job = getattr(box, 'job_valor', None)
        if job:
            box.after_cancel(job)
    palco(box).entrar(box, iniciar)
    box.bind('<Destroy>', parar, add='+')


def detalhes_em_lista(parent, pares):
    """Cada par rótulo/valor é um cartão próprio, separado por um respiro."""
    for indice, (rotulo, valor) in enumerate(pares):
        linha = tk.Frame(parent, bg=BG, padx=18, pady=10)
        linha.pack(fill='x', pady=(0, 6))
        cartao_de_linha(linha, CARTAO, raio=12)
        a = texto(linha, rotulo, size=12)
        a.pack(side='left')
        b = texto(linha, valor, size=12)
        b.pack(side='right')
        entrada_de_linha(linha, (a, b), (), indice)


def grade_em_cartas(parent, titulos, linhas, larguras=(150,), destacar_primeira=False):
    """Tabela simples (primeira coluna à esquerda, valores à direita) em cartas:
    um cabeçalho discreto e uma carta por linha."""
    def colunas(frame):
        frame.columnconfigure(0, weight=1)
        for coluna in range(1, len(titulos)):
            frame.columnconfigure(coluna, minsize=larguras[min(coluna-1, len(larguras)-1)])
    cabecalho = tk.Frame(parent, bg=fundo(parent), padx=18)
    cabecalho.pack(fill='x', pady=(0, 4))
    colunas(cabecalho)
    for coluna, titulo in enumerate(titulos):
        tk.Label(cabecalho, text=titulo, bg=fundo(parent), fg=MUTED, font=(fonte.FAMILIA, 10)).grid(
            row=0, column=coluna, sticky='w' if coluna == 0 else 'e')
    cartas = []
    for indice, valores in enumerate(linhas):
        linha = tk.Frame(parent, bg=BG, padx=18, pady=8)
        linha.pack(fill='x', pady=(0, 6))
        cartao_de_linha(linha, CARTAO, raio=12)
        colunas(linha)
        peso = 'bold' if destacar_primeira and indice == 0 else 'normal'
        rotulos = []
        for coluna, valor in enumerate(valores):
            rotulo = tk.Label(linha, text=valor, bg=CARTAO, fg=TEXT, font=(fonte.FAMILIA, 11, peso))
            rotulo.grid(row=0, column=coluna, sticky='w' if coluna == 0 else 'e')
            rotulos.append(rotulo)
        entrada_de_linha(linha, rotulos, (), indice)
        cartas.append(linha)
    return cartas


def contorno(x1, y1, x2, y2, r):
    """Pontos de um retângulo de cantos arredondados (polígono suavizado do Tk)."""
    r = max(0, min(r, (x2-x1)/2, (y2-y1)/2))
    return (x1+r, y1, x2-r, y1, x2, y1, x2, y1+r, x2, y2-r, x2, y2,
            x2-r, y2, x1+r, y2, x1, y2, x1, y2-r, x1, y1+r, x1, y1)


def cor_de_cartao(accent=None):
    """Superfície do cartão: um cinza um pouco acima do fundo, com um leve tom da cor da compra."""
    return CARTAO if not accent else misturar(CARTAO, accent, .09)


def cartao_de_linha(linha, cor, raio=16):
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
            tela.create_polygon(contorno(0, 0, w, h, raio), smooth=True, splinesteps=12,
                                fill=linha.cor_fundo, outline='', tags='cartao')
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
        if atraso is None:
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
    divisor.configure(bg=BG)

    def quadro(t):
        divisor.configure(bg=misturar(BG, cor, t) if t < 1 else cor)
    tween(divisor, 0.5, quadro, PADRAO, atraso=atraso, imediato=False)


def cantos(box, w, h, cor_fora=BG, r=14):
    """Tampa o que a decoração vaza pelos cantos arredondados do cartão.

    Usa a mesma curva do polígono suavizado do Tk: uma quadrática entre os
    pontos médios de cada lado do canto, com o vértice como controle."""
    m = r/2
    for vx, vy, ax, ay, bx, by in ((w, 0, w-m, 0, w, m), (w, h, w, h-m, w-m, h),
                                   (0, h, m, h, 0, h-m), (0, 0, 0, m, m, 0)):
        pontos = [vx, vy]
        for k in range(13):
            t = k/12
            pontos += [(1-t)**2*ax + 2*(1-t)*t*vx + t*t*bx, (1-t)**2*ay + 2*(1-t)*t*vy + t*t*by]
        box.create_polygon(*pontos, fill=cor_fora, outline='')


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


def marca_dagua(box, w, h, cor, ink, icone, e):
    """O ícone da compra grande e inclinado no canto, cortado pela borda.
    Na entrada ele sobe um pouco e acende."""
    local = quartica(max(0.0, min(1.0, e * 1.6)))
    tom = round(local * 8) / 8  # Poucos tons para não encher o cache.
    if tom <= 0:
        return
    imagem = foto_grande(box, icone, 236, misturar(cor, ink, .17 * tom), giro=-14)
    box.create_image(w - 140, h - 30 + 36 * (1 - local), image=imagem, tags='icone')


def destaque(parent, rotulo, valor, contexto='', cor='#373633', progresso=None, icone=None):
    """Cartão de resumo. Com `icone`, a decoração é o ícone da compra em marca d'água."""
    if tinta(cor) != '#ffffff':
        cor = misturar(cor, BG, .70)
    ink = TEXT
    if icone is not None:
        try:
            icone = validar_icone(icone) or 'package'
        except ValueError:
            icone = None  # Ícone desconhecido: fica a decoração padrão.
    box = tk.Canvas(parent, bg=BG, height=146 if contexto or progresso is not None else 100, bd=0, highlightthickness=0)
    box.pack(fill='x', pady=(2, 16))
    box.valor_final = valor
    box.valor_exibido = valor
    box.icone = icone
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
        r=14
        box.create_polygon(r,0,w-r,0,w,0,w,r,w,h-r,w,h,w-r,h,r,h,0,h,0,h-r,0,r,0,0,
                           smooth=True,splinesteps=20,fill=cor,outline='')
        mistura = misturar(cor, ink, .18)
        if icone:
            marca_dagua(box, w, h, cor, ink, icone, e)
            cantos(box, w, h)
        else:
            ondas_do_canto(box, w, h, cor, mistura, e)
        texto_cor = misturar(cor, ink, min(1.0, e * 2.2))
        box.create_text(24, 21, text=rotulo, fill=texto_cor, anchor='w', font=(fonte.FAMILIA, 13))
        box.create_text(22, 64, text=box.valor_exibido, fill=texto_cor, anchor='w', font=(fonte.SERIFA, 36), tags='valor')
        if contexto:
            box.create_text(24, 108, text=contexto, fill=misturar(cor, ink, max(0.0, min(1.0, e * 2.2 - .35))),
                            anchor='w', font=(fonte.FAMILIA, 12))
        if progresso is not None:
            box.create_line(24, 128, 224, 128, fill=mistura, width=4)
            if progresso:
                barra = 200 * min(1, progresso) * quartica(max(0.0, min(1.0, e * 1.4 - .2)))
                if barra > 0:
                    box.create_line(24, 128, 24+barra, 128, fill=ink, width=4, capstyle='round')
    box.bind('<Configure>', desenhar)

    def entrar(atraso, ordem=0):
        def aplicar(t):
            box.entrada = t
            desenhar()
        if atraso is None:
            aplicar(1.0)
            return
        tween(box, 1.1, aplicar, lambda t: t, atraso=atraso)
    palco(box).entrar(box, entrar)
    return box


class Lista(Frame):
    """Linhas de consulta como cartas separadas, no estilo do modo cartão."""
    RESPIRO = 8

    def __init__(self, parent, compras=False):
        super().__init__(parent)
        self.itens = {}
        self.compras = compras
        self.pack(fill='x')

    def colunas_compra(self, linha):
        for coluna, largura in enumerate((100, 56, 0, 114, 114, 114, 86, 44)):
            linha.columnconfigure(coluna, minsize=largura, weight=int(coluna==2))

    def cabecalho_compras(self):
        cabecalho=tk.Frame(self,bg=BG,padx=14)
        cabecalho.pack(fill='x',pady=(8,6))
        self.colunas_compra(cabecalho)
        for coluna, titulo in ((0,'Vencimento'),(2,'Compra'),(3,'Parcela'),(4,'Total'),(5,'Saldo')):
            lado='w' if coluna<3 else 'e'
            tk.Label(cabecalho,text=titulo,bg=BG,fg=MUTED,anchor=lado).grid(row=0,column=coluna,sticky=lado,padx=4)

    def linha(self, chave, nome, subtitulo, data, valor, accent, icone, abrir, pagar=None, *, total_compra='', saldo=''):
        if self.compras and not self.itens:
            self.cabecalho_compras()
        linha = tk.Frame(self, bg=BG, pady=12, padx=14)
        cor = CORES.get(accent, CORES['Branco'])
        fundo = cor_de_cartao(cor)
        cartao_de_linha(linha, fundo)
        if self.compras:
            self.colunas_compra(linha)
        linha.pack(fill='x', pady=(0, self.RESPIRO))
        self.itens[chave] = linha
        linha.columnconfigure(2, weight=1)
        dia = tk.Label(linha, text=data, width=0 if self.compras else 12, anchor='w', bg=fundo, fg=MUTED)
        dia.grid(row=0, column=0, rowspan=2,sticky='w',padx=4)
        # Ícone num círculo da cor da compra, como nas linhas do modo cartão.
        marca = tk.Canvas(linha, width=40, height=40, bg=fundo, bd=0, highlightthickness=0)
        marca.create_oval(1, 1, 39, 39, fill=cor, outline='')
        marca.imagem = foto(linha, icone, 22, tinta(cor))
        marca.create_image(20, 20, image=marca.imagem)
        marca.grid(row=0, column=1, rowspan=2, padx=(0, 14))
        titulo = tk.Label(linha, text=nome, anchor='w', width=1, bg=fundo, fg=TEXT, font=(fonte.FAMILIA, 14, 'bold'))
        titulo.grid(row=0, column=2, sticky='ew')
        nota = tk.Label(linha, text=subtitulo, anchor='w', bg=fundo, fg=MUTED)
        nota.grid(row=1, column=2, sticky='w')
        total = tk.Label(linha, text=valor, anchor='e', fg=TEXT, bg=fundo, font=(fonte.FAMILIA, 14, 'bold'))
        total.grid(row=0, column=3, rowspan=2, sticky='e', padx=4)
        clicaveis=[linha, linha.tela_cartao, dia, marca, titulo, nota, total]
        if self.compras:
            for coluna, quantia in ((4,total_compra),(5,saldo)):
                detalhe=tk.Label(linha,text=quantia,fg=MUTED,bg=fundo,anchor='e')
                detalhe.grid(row=0,column=coluna,rowspan=2,sticky='e',padx=4)
                clicaveis.append(detalhe)
        botoes = []
        if pagar:
            # Um tom acima da carta, para o botão não sumir em cartas de cor parecida.
            botao_pagar = Button(linha, 'Pagar', pagar, icon='check', width=80,
                                 fill=misturar(fundo, TEXT, .08), hover_color=misturar(fundo, TEXT, .16))
            botao_pagar.grid(row=0, column=6, rowspan=2)
            botoes.append(botao_pagar)
        linha.abrir=IconButton(linha, 'Abrir '+nome, abrir, 'next', width=44, fill=fundo,
                               hover_color=misturar(fundo, TEXT, .12))
        linha.abrir.acompanha_carta = True
        linha.abrir.grid(row=0, column=7 if self.compras else 4, rowspan=2)
        botoes.append(linha.abrir)
        for widget in clicaveis:
            widget.configure(cursor='hand2')
            widget.bind('<Button-1>', lambda event: abrir())
        realce_de_linha(linha)
        textos = [w for w in clicaveis if isinstance(w, tk.Label)]
        entrada_de_linha(linha, textos, botoes, len(self.itens) - 1)


def realce_de_linha(linha, fundos=None):
    """A carta inteira clareia ao passar o mouse, com um fade curto de cor."""
    movimento = Animacao(linha)
    linha.realcada = False
    base = linha.cor_cartao
    acesa = misturar(base, TEXT, .06)

    def animar(ativo):
        if ativo == linha.realcada:
            return
        linha.realcada = ativo
        origem = linha.cor_fundo
        alvo = acesa if ativo else base
        movimento.iniciar(lambda t: linha.pintar(misturar(origem, alvo, t) if t < 1 else alvo),
                          0.14 if ativo else 0.22)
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
