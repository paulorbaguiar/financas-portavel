"""Modo cartão: carrossel de cartões planos e itens que descem em cascata do cartão ativo.

Tudo é desenhado em um único Canvas, no relógio de movimento.py; parado, o
carrossel não consome nada. Cartões e linhas são peças que só se refazem quando
mudam de tamanho ou cor: no resto do tempo, apenas andam.
"""
import fonte
import math
import sqlite3
import time
from itertools import count
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk
from PIL import ImageTk

from acentos import tinta
from cartoes import CORES_CARTAO
from editorial_ui import misturar
from formas import disco, forma
from movimento import CURTO, PADRAO, existe, relogio
from icones_compras import foto
from icones_ui import desenhar
from material_ui import BG, SURFACE, TEXT, MUTED, EDGE, Frame, Button, Combobox, Animacao, texto, fundo

SEM_CARTAO = '#5b5852'
SOMBRA = '#161615'
SEM_DIA = 'Sem dia definido'


def limitar(valor, minimo=0.0, maximo=1.0):
    return max(minimo, min(maximo, valor))


def nivel(t):
    """Opacidade em 48 degraus: invisível a olho nu, e quadros vizinhos reaproveitam as imagens."""
    return round(t * 48) / 48


def suave(t):
    return 1 - (1 - t) ** 3


def elastico(t, folga=1.70158):
    """Passa um pouco do destino e volta: o leve bounce do carrossel."""
    t -= 1
    return 1 + (folga + 1) * t ** 3 + folga * t ** 2


def cor_do_grupo(grupo):
    return grupo.get('cor') or SEM_CARTAO


def fonte_cartao(canvas, tamanho, peso='normal'):
    """Fontes medidas no próprio canvas, guardadas por tamanho."""
    cache = canvas.__dict__.setdefault('_fontes_cartao', {})
    chave = (tamanho, peso)
    if chave not in cache:
        cache[chave] = tkfont.Font(canvas, family=fonte.FAMILIA, size=tamanho, weight=peso)
    return cache[chave]


def nome_que_cabe(canvas, nome, limite, tamanho):
    """Medir texto é o mais caro de um cartão em movimento: cada resposta é guardada."""
    cache = canvas.__dict__.setdefault('_nomes_cartao', {})
    chave = (nome, int(limite), tamanho)
    if chave not in cache:
        if len(cache) > 600:
            cache.clear()
        cache[chave] = ajustar_nome(canvas, *chave)
    return cache[chave]


def ajustar_nome(canvas, nome, limite, tamanho):
    """Diminui o nome até caber ao lado do valor e, se ainda assim não couber, corta com reticências."""
    minimo = max(6, round(tamanho * .78))
    for t in range(tamanho, minimo - 1, -1):
        fonte = fonte_cartao(canvas, -t, 'bold')
        if fonte.measure(nome) <= limite:
            return nome, fonte
    fonte = fonte_cartao(canvas, -minimo, 'bold')
    texto_cortado = nome
    while texto_cortado and fonte.measure(texto_cortado + '…') > limite:
        texto_cortado = texto_cortado[:-1]
    return texto_cortado.rstrip() + '…', fonte


def desenhar_cartao(canvas, cx, cy, largura, grupo, apagar=0.0, destaque=0.0):
    """Cartão de crédito plano: faixas geométricas, chip, aproximação e nome."""
    altura = largura / 1.586
    x1, y1, x2, y2 = cx - largura/2, cy - altura/2, cx + largura/2, cy + altura/2
    k = largura / 300
    raio = largura * .075
    tom = (lambda cor: misturar(cor, BG, apagar)) if apagar > 0 else (lambda cor: cor)
    px = lambda tamanho: -max(6, round(tamanho * k))
    if grupo['tipo'] == 'novo':
        borda = misturar(MUTED, SURFACE, .35 - .35*destaque)
        forma(canvas, x1, y1, x2, y2, raio, fill=tom(SURFACE), outline=tom(borda), width=max(1, 1.6*k))
        s, espessura, meio = 15*k, max(1.5, 2.6*k), cy - altura*.09
        canvas.create_line(cx-s, meio, cx+s, meio, fill=tom(TEXT), width=espessura, capstyle='round')
        canvas.create_line(cx, meio-s, cx, meio+s, fill=tom(TEXT), width=espessura, capstyle='round')
        canvas.create_text(cx, cy + altura*.2, text='Novo cartão', fill=tom(MUTED), font=(fonte.FAMILIA, px(15), 'bold'))
        return
    base = cor_do_grupo(grupo)
    tinta_cartao = tinta(base)
    forma(canvas, x1, y1, x2, y2, raio, fill=tom(base), outline='')
    claro = misturar(base, '#ffffff', .20)
    escuro = misturar(base, tinta_cartao, .07)
    canvas.create_polygon(x2 - largura*.50, y1, x2 - raio, y1, x2, y1 + raio, x2, y1 + altura*.66,
                          fill=tom(claro), outline='')
    canvas.create_polygon(x1, y2 - altura*.46, x1 + largura*.64, y2, x1 + raio, y2, x1, y2 - raio,
                          fill=tom(escuro), outline='')
    # Chip e símbolo de aproximação.
    chip = misturar(base, '#fff1cf', .55)
    cx1, cy1 = x1 + largura*.085, y1 + altura*.37
    cx2, cy2 = cx1 + largura*.135, cy1 + altura*.165
    forma(canvas, cx1, cy1, cx2, cy2, 5*k, fill=tom(chip), outline='')
    linha_chip = tom(misturar(chip, tinta_cartao, .22))
    canvas.create_line(cx1, (cy1+cy2)/2, cx2, (cy1+cy2)/2, fill=linha_chip, width=max(1, k))
    canvas.create_line((cx1+cx2)/2, cy1, (cx1+cx2)/2, cy2, fill=linha_chip, width=max(1, k))
    onda = tom(misturar(base, tinta_cartao, .38))
    ox, oy = cx2 + largura*.05, (cy1+cy2)/2
    for i, r in enumerate((6, 11, 16)):
        r *= k
        canvas.create_arc(ox - r, oy - r, ox + r, oy + r, start=-38, extent=76, style='arc',
                          outline=onda, width=max(1, 1.6*k))
    if largura < 120:
        return
    secundaria = tom(misturar(tinta_cartao, base, .28))
    canvas.create_text(x1 + largura*.085, y1 + altura*.17, text=grupo.get('resumo', ''), anchor='w',
                       fill=secundaria, font=fonte_cartao(canvas, px(12)))
    canvas.create_text(x2 - largura*.085, y1 + altura*.17, text='finanças.', anchor='e',
                       fill=tom(tinta_cartao), font=(fonte.SERIFA, px(15), 'italic'))
    margem = largura * .085
    limite_nome = largura - 2 * margem
    if grupo.get('valor'):
        fonte_valor = fonte_cartao(canvas, px(14), 'bold')
        fonte_rotulo = fonte_cartao(canvas, px(10))
        ocupado = max(fonte_valor.measure(grupo['valor']), fonte_rotulo.measure(grupo.get('valor_rotulo', '')))
        ao_lado = limite_nome - ocupado - 14 * k
        nome, _ = nome_que_cabe(canvas, grupo['nome'], max(20, ao_lado), -px(19))
        # Nome longo demais para dividir a linha com o valor: o valor sobe para a altura do chip.
        if nome == grupo['nome']:
            base_valor, limite_nome = y2 - altura*.17, ao_lado
        else:
            base_valor = oy + altura*.06
        canvas.create_text(x2 - margem, base_valor - altura*.12, text=grupo.get('valor_rotulo', ''), anchor='e',
                           fill=secundaria, font=fonte_rotulo)
        canvas.create_text(x2 - margem, base_valor, text=grupo['valor'], anchor='e',
                           fill=tom(tinta_cartao), font=fonte_valor)
    nome, fonte_nome = nome_que_cabe(canvas, grupo['nome'], max(20, limite_nome), -px(19))
    canvas.create_text(x1 + margem, y2 - altura*.17, text=nome, anchor='w',
                       fill=tom(tinta_cartao), font=fonte_nome)


class Carrossel(tk.Canvas):
    """Cartões na horizontal; o do meio é o ativo e libera seus itens em cascata."""
    LINHA = 62
    ESPACO = 8
    TOPO = 34

    def __init__(self, parent, grupos, *, ativo=None, ao_mudar=None, abrir_cartao=None,
                 pronto=None, vazio='Nenhum item neste cartão'):
        super().__init__(parent, bg=BG, highlightthickness=0, bd=0, takefocus=True, height=320)
        self.grupos = grupos
        self.ao_mudar = ao_mudar
        self.abrir_cartao = abrir_cartao
        self.pronto = pronto
        self.vazio = vazio
        chaves = [g['chave'] for g in grupos]
        self.indice = chaves.index(ativo) if ativo in chaves else 0
        self.pos = self.pos_origem = float(self.indice)
        self.pos_t0 = None
        self.entrada_t0 = None
        self.linhas = []
        self.realce = {}
        self.sobre = None
        self.arraste = None
        self.acumulado = 0.0
        self.ultimo_passo = 0.0
        self.job = None
        self.ultimo_quadro = None
        self.pecas = {}
        self.contador = count()
        self.esperando = None
        self.altura = 0
        self.alvos = []
        self.fonte_titulo = tkfont.Font(self, family=fonte.FAMILIA, size=-15, weight='bold')
        self.fonte_nota = tkfont.Font(self, family=fonte.FAMILIA, size=-12)
        self.cortes = {}
        self.reduzido = getattr(self._root(), 'movimento_reduzido', False)
        self.bind('<Configure>', self.redimensionar)
        self.bind('<Map>', self.ao_mapear, add='+')
        self.bind('<Destroy>', self.encerrar, add='+')
        self.bind('<Motion>', self.mover)
        self.bind('<Leave>', lambda e: self.definir_sobre(None))
        self.bind('<ButtonPress-1>', self.pressionar)
        self.bind('<B1-Motion>', self.arrastar)
        self.bind('<ButtonRelease-1>', self.soltar)
        self.bind('<Left>', lambda e: self.ir_para(self.indice - 1))
        self.bind('<Right>', lambda e: self.ir_para(self.indice + 1))
        self.bind('<Return>', lambda e: self.acionar(self.indice))
        self.bind('<Shift-MouseWheel>', self.roda_horizontal)
        if self.tk.call('info', 'commands', '::tk::PreciseScrollDeltas'):
            self.bind('<TouchpadScroll>', self.gesto)
        self.preparar_linhas(None)
        self.ajustar_altura()

    # ---- tempo -------------------------------------------------------
    def progresso(self, inicio, duracao, atraso=0.0, agora=None):
        if self.reduzido:
            return 1.0
        if inicio is None:
            return 0.0
        agora = relogio(self).agora if agora is None else agora
        return limitar((agora - inicio - atraso) / duracao)

    def ao_mapear(self, event=None):
        if self.entrada_t0 is not None or self.esperando:
            return
        limite = time.perf_counter() + 1.5

        def conferir():
            self.esperando = None
            if not self.winfo_exists():
                return
            # Entre telas a página nasce por baixo; os cartões esperam ficar visíveis.
            if self.pronto and not self.pronto() and time.perf_counter() < limite:
                self.esperando = self.after(30, conferir)
                return
            self.iniciar_entrada()
        self.esperando = self.after(20, conferir)

    def iniciar_entrada(self):
        agora = relogio(self).agora
        self.entrada_t0 = agora
        for linha in self.linhas:
            linha['t0'] = agora + .16
        self.animar()

    def encerrar(self, event=None):
        if event is not None and event.widget is not self:
            return
        if self.esperando:
            self.after_cancel(self.esperando)
        self.esperando = None
        if self.job is not None:
            relogio(self).remover(self.job)
        self.job = None

    def redimensionar(self, event=None):
        # A altura depende da largura: acertar já evita que a página se mexa no fim da entrada.
        self.ajustar_altura()
        self.animar()

    def animar(self):
        if self.job is None and existe(self):
            self.job = relogio(self).adicionar(self.quadro)

    def quadro(self, agora):
        if not existe(self):
            self.job = None
            return False
        dt = agora - (self.ultimo_quadro or agora)
        movendo = self.desenhar(agora, dt)
        self.ultimo_quadro = agora if movendo else None
        if not movendo:
            self.job = None
        return movendo

    # ---- geometria ---------------------------------------------------
    VAO = 26          # espaço igual entre as bordas de cartões vizinhos
    MARGEM_SETA = 76  # faixa livre nas laterais para as setas

    def medidas(self):
        largura = max(320, self.winfo_width())
        # O ativo e um vizinho de cada lado cabem inteiros, sobrando espaço para as setas.
        cabe = (largura / 2 - self.VAO - self.MARGEM_SETA) / (.5 + self.escala(1))
        cartao = min(340, max(190, cabe))
        altura = cartao / 1.586
        return largura, cartao, altura, self.deslocamento(1, cartao)

    def deslocamento(self, d, cartao):
        """Distância do centro até o cartão na posição d, com o mesmo vão entre todas as bordas."""
        sinal = -1 if d < 0 else 1
        d = abs(d)
        borda = lambda k: cartao * self.escala(k) / 2
        inteiro = int(d)
        x = sum(borda(k) + self.VAO + borda(k + 1) for k in range(inteiro))
        resto = d - inteiro
        if resto:
            x += resto * (borda(inteiro) + self.VAO + borda(inteiro + 1))
        return sinal * x

    def faixa(self):
        _, _, altura, _ = self.medidas()
        centro = self.TOPO + altura/2
        pontos = self.TOPO + altura + 34
        return centro, pontos, pontos + 30

    def ajustar_altura(self):
        _, _, inicio = self.faixa()
        visiveis = [l for l in self.linhas if l['saida'] is None]
        quantidade = max([1, len(visiveis)] + [l['j'] + 1 for l in self.linhas])
        altura = round(inicio + quantidade * (self.LINHA + self.ESPACO) + 20)
        if altura != self.altura:
            self.altura = altura
            self.configure(height=altura)

    def escala(self, distancia):
        d = abs(distancia)
        return 1 - .2 * min(1, d) - .08 * limitar(d - 1)

    # ---- cascata -----------------------------------------------------
    def preparar_linhas(self, inicio):
        grupo = self.grupos[self.indice] if self.grupos else None
        itens = grupo['itens'] if grupo else []
        if grupo and not itens:
            texto_vazio = 'Clique no cartão para cadastrar um novo' if grupo['tipo'] == 'novo' else self.vazio
            itens = [dict(vazio=True, titulo=texto_vazio)]
        for j, item in enumerate(itens):
            self.linhas.append(dict(item=item, j=j, t0=inicio, saida=None, cor=cor_do_grupo(grupo)))

    def trocar_linhas(self):
        agora = relogio(self).agora
        havia = False
        for linha in self.linhas:
            if linha['saida'] is None:
                linha['saida'] = agora
                havia = True
        self.realce.clear()
        self.preparar_linhas(agora + (.16 if havia else .05))
        self.ajustar_altura()

    def ir_para(self, indice, contar=True):
        if not self.grupos:
            return 'break'
        indice = max(0, min(len(self.grupos) - 1, indice))
        self.pos_origem = self.pos
        self.pos_t0 = relogio(self).agora
        if indice != self.indice:
            self.indice = indice
            self.trocar_linhas()
            if self.ao_mudar:
                self.ao_mudar(self.grupos[indice]['chave'])
        self.animar()
        return 'break'

    def acionar(self, indice):
        grupo = self.grupos[indice] if 0 <= indice < len(self.grupos) else None
        if grupo and grupo['tipo'] in ('cartao', 'novo') and self.abrir_cartao:
            self.abrir_cartao(grupo)
        return 'break'

    # ---- desenho -----------------------------------------------------
    def cortar(self, texto_linha, fonte, limite):
        chave = (texto_linha, str(fonte), int(limite))
        if chave not in self.cortes:
            resultado = texto_linha
            if fonte.measure(resultado) > limite:
                while resultado and fonte.measure(resultado + '…') > limite:
                    resultado = resultado[:-1]
                resultado = resultado.rstrip() + '…'
            if len(self.cortes) > 600:
                self.cortes.clear()
            self.cortes[chave] = resultado
        return self.cortes[chave]

    def peca(self, chave, estado, x, y, pintar):
        """Um cartão ou uma linha. Só é refeito se `estado` mudar; senão, apenas anda.
        A posição é inteira, para as partes andarem juntas em vez de tremer entre si."""
        x, y = round(x), round(y)
        etiqueta, anterior, ox, oy = self.pecas.get(chave) or (f'peca{next(self.contador)}', None, x, y)
        if anterior != estado:
            self.delete(etiqueta)
            pintar(x, y)
            # O que acabou de ser desenhado é o único sem dono.
            self.addtag_withtag(etiqueta, '!peca&&!solto')
            self.addtag_withtag('peca', etiqueta)
        else:
            if (x, y) != (ox, oy):
                self.move(etiqueta, x - ox, y - oy)
            self.tag_raise(etiqueta)
        self.pecas[chave] = (etiqueta, estado, x, y)
        self.presentes.add(chave)

    def soltar_desenho(self):
        """O que foi desenhado fora das peças vale só para este quadro."""
        self.addtag_withtag('solto', '!peca&&!solto')

    def desenhar(self, agora, dt=0.0):
        self.delete('solto')
        self.presentes = set()
        self.alvos = []
        largura, cartao, altura_cartao, passo = self.medidas()
        centro_y, pontos_y, inicio_linhas = self.faixa()
        meio = largura / 2
        movendo = False

        if self.pos_t0 is not None and self.arraste is None:
            t = self.progresso(self.pos_t0, .55, agora=agora)
            self.pos = self.pos_origem + (self.indice - self.pos_origem) * elastico(t, 1.25)
            if t >= 1:
                self.pos = float(self.indice)
                self.pos_t0 = None
            else:
                movendo = True

        # 1. Itens do cartão ativo: saem de trás dele e descem em cascata.
        largura_linha = min(largura - 48, 820)
        x_linha = (largura - largura_linha) / 2
        restantes = []
        for linha in reversed(self.linhas):
            j = linha['j']
            alvo_y = inicio_linhas + j * (self.LINHA + self.ESPACO)
            if linha['saida'] is not None:
                t = self.progresso(linha['saida'], .2, agora=agora)
                if t >= 1:
                    continue
                movendo = True
                y = alvo_y - 16 * suave(t)
                apagar = suave(t)
                w = largura_linha
            else:
                atraso = min(j, 14) * .035 + max(0, j - 14) * .012
                t = self.progresso(linha['t0'], .45, atraso, agora)
                if t < 1:
                    movendo = True
                if t <= 0:
                    restantes.append(linha)
                    continue
                origem_y = centro_y + altura_cartao/2 - self.LINHA
                y = origem_y + (alvo_y - origem_y) * elastico(t, .9)
                apagar = 1 - suave(limitar(t * 1.35))
                w = cartao * .86 + (largura_linha - cartao * .86) * suave(t)
            restantes.append(linha)
            w = 2 * round(w/2)
            x1 = round(meio - w/2 if w < largura_linha else x_linha)
            apagar = nivel(apagar)
            acesa = self.realce.get(('linha', id(linha)), 0.0)
            self.peca(('linha', id(linha)), (w, apagar, acesa), x1, y,
                      lambda x, y: self.desenhar_linha(linha, x, y, x + w, apagar, acesa))
            if linha['saida'] is None and apagar < .5 and not linha['item'].get('vazio'):
                self.alvos.append(('linha', (x1, y, x1 + w, y + self.LINHA), linha))
        self.linhas = restantes[::-1]
        if not movendo:
            self.ajustar_altura()

        # 2. Indicadores: o do cartão ativo se alonga conforme ele chega ao centro.
        aparecer = self.progresso(self.entrada_t0, .35, .15, agora)
        if len(self.grupos) > 1 and aparecer > 0:
            r, vao = 3.5, 9
            larguras = [2*r + 16 * max(0, 1 - abs(i - self.pos)) for i in range(len(self.grupos))]
            total = sum(larguras) + vao * (len(larguras) - 1)
            x = meio - total/2
            for i, wd in enumerate(larguras):
                proximidade = max(0, 1 - abs(i - self.pos))
                cor = misturar(misturar(MUTED, BG, .55), cor_do_grupo(self.grupos[i]), proximidade)
                cor = misturar(cor, BG, 1 - aparecer)
                self.pilula(x, pontos_y - r, x + wd, pontos_y + r, cor)
                self.alvos.append(('ponto', (x - vao/2, pontos_y - 10, x + wd + vao/2, pontos_y + 10), i))
                x += wd + vao

        # 3. Cartões: a entrada faz cada um subir como bolha, com um leve bounce.
        self.soltar_desenho()
        ordem = sorted(range(len(self.grupos)), key=lambda i: -abs(i - self.pos))
        for i in ordem:
            grupo = self.grupos[i]
            d = i - self.pos
            if abs(d) > 3.2:
                continue
            s = self.escala(d)
            atraso = abs(i - self.indice) * .05
            t = self.progresso(self.entrada_t0, .55, atraso, agora)
            if t < 1:
                movendo = True
            p = elastico(t, 1.3) if t > 0 else 0
            subida = (1 - p) * 110
            # Pouca escala: o texto só existe em tamanhos inteiros e, crescendo muito, anda aos degraus.
            s *= .88 + .12 * p
            apagar = 1 - suave(limitar(t * 1.7))
            apagar = 1 - (1 - apagar) * (1 - .45 * min(1, abs(d)))
            # Além do vizinho, o cartão some em vez de ficar cortado pela borda.
            apagar = 1 - (1 - apagar) * (1 - suave(limitar((abs(d) - 1) / .7)))
            if apagar >= .995:
                continue
            chave_realce = ('cartao', i)
            erguer = self.realce.get(chave_realce, 0.0)
            w = 2 * round(cartao * s / 2)
            apagar = nivel(apagar)
            cx = meio + self.deslocamento(d, cartao)
            cy = centro_y + subida - 6 * erguer
            if cx + w/2 < -20 or cx - w/2 > largura + 20:
                continue
            if 0 < t < 1:
                self.bolhas(cx, centro_y + altura_cartao/2, w, cor_do_grupo(grupo), t)
                self.soltar_desenho()
            h = w / 1.586
            apagar_sombra = nivel(max(apagar, .25 + .4 * min(1, abs(d))))

            def pintar(cx, cy):
                self.create_oval(cx - w*.42, cy + h/2 - 4 + 6*erguer, cx + w*.42, cy + h/2 + 12 + 4*erguer,
                                 fill=misturar(SOMBRA, BG, apagar_sombra), outline='')
                desenhar_cartao(self, cx, cy, w, grupo, apagar, erguer)
            self.peca(chave_realce, (w, apagar, apagar_sombra, erguer), cx, cy, pintar)
            self.alvos.append(('cartao', (cx - w/2, cy - h/2, cx + w/2, cy + h/2), i))

        # Setas laterais para quem prefere clicar.
        for direcao, existe in ((-1, self.indice > 0), (1, self.indice < len(self.grupos) - 1)):
            if not existe:
                continue
            aparecer = self.progresso(self.entrada_t0, .3, .25, agora)
            if aparecer <= 0:
                continue
            # No meio do espaço livre entre a borda da janela e o cartão vizinho.
            vizinho = meio - self.deslocamento(1, cartao) - cartao * self.escala(1) / 2
            x = max(26, vizinho / 2)
            x = x if direcao < 0 else largura - x
            acesa = self.realce.get(('seta', direcao), 0.0)
            fundo_seta = misturar(misturar(SURFACE, EDGE, acesa), BG, 1 - aparecer)
            disco(self, x, centro_y, 19, fundo_seta)
            tinta_seta = misturar(TEXT, BG, 1 - aparecer)
            self.create_line(x + 4*direcao*-1, centro_y - 7, x + 4*direcao, centro_y, x + 4*direcao*-1, centro_y + 7,
                             fill=tinta_seta, width=2, capstyle='round', joinstyle='round')
            self.alvos.append(('seta', (x - 22, centro_y - 22, x + 22, centro_y + 22), direcao))

        # Realce suave (linhas, cartão ativo e setas) seguindo o ponteiro.
        for chave in set(self.realce) | ({self.sobre} if self.sobre else set()):
            alvo = 1.0 if chave == self.sobre else 0.0
            atual = self.realce.get(chave, 0.0)
            novo = alvo if self.reduzido else atual + (alvo - atual) * (1 - math.exp(-(dt or .007) / .07))
            if abs(novo - alvo) < .02:
                novo = alvo
            else:
                movendo = True
            if novo == 0.0:
                self.realce.pop(chave, None)
            else:
                self.realce[chave] = novo
        self.soltar_desenho()
        for chave in self.pecas.keys() - self.presentes:
            self.delete(self.pecas.pop(chave)[0])
        return movendo

    def pilula(self, x1, y1, x2, y2, cor):
        forma(self, x1, y1, x2, y2, (y2 - y1) / 2, cor)

    def bolhas(self, cx, base, largura, cor, t):
        for deslocamento, raio, fase in ((-.3, 7, 0), (.06, 4.5, .12), (.3, 9, .05), (-.08, 5.5, .22)):
            u = limitar((t - fase) / .8)
            if u <= 0 or u >= 1:
                continue
            y = base + 40 - u * largura * 1.05
            x = cx + deslocamento * largura + 6 * (u - .5) * (1 if deslocamento > 0 else -1)
            r = raio * (largura / 300) * (.6 + .6 * u)
            self.create_oval(x - r, y - r, x + r, y + r, outline=misturar(cor, BG, .2 + .8 * u), width=2)

    def desenhar_linha(self, linha, x1, y, x2, apagar, acesa):
        item, cor = linha['item'], linha['cor']
        tom = lambda c: misturar(c, BG, apagar) if apagar > 0 else c
        if item.get('vazio'):
            self.create_text((x1 + x2)/2, y + self.LINHA/2, text=item['titulo'], fill=tom(MUTED),
                             font=(fonte.FAMILIA, -14))
            return
        fundo_linha = misturar(cor, BG, .86 - .08 * acesa)
        forma(self, x1, y, x2, y + self.LINHA, 16, fill=tom(fundo_linha), outline='')
        meio = y + self.LINHA/2
        disco(self, x1 + 31, meio, 17, tom(cor))
        if apagar < .3:
            if item.get('letra'):
                self.create_text(x1 + 31, meio, text=item['letra'], fill=tinta(cor), font=(fonte.SERIFA, -18))
            elif 'imagem' not in linha:
                linha['imagem'] = foto(self, item.get('icone', ''), 20, tinta(cor))
            if 'imagem' in linha:
                self.create_image(x1 + 31, meio, image=linha['imagem'])
        largura = x2 - x1
        espaco_texto = max(60, largura - 64 - 210)
        self.create_text(x1 + 62, meio - 9, anchor='w', fill=tom(TEXT), font=self.fonte_titulo,
                         text=self.cortar(item['titulo'], self.fonte_titulo, espaco_texto))
        self.create_text(x1 + 62, meio + 11, anchor='w', fill=tom(MUTED), font=self.fonte_nota,
                         text=self.cortar(item.get('subtitulo', ''), self.fonte_nota, espaco_texto))
        if largura > 300:
            self.create_text(x2 - 18, meio - 9, anchor='e', fill=tom(TEXT), font=self.fonte_titulo,
                             text=item.get('valor', ''))
            self.create_text(x2 - 18, meio + 11, anchor='e', fill=tom(MUTED), font=self.fonte_nota,
                             text=item.get('data', ''))

    # ---- interação ---------------------------------------------------
    def alvo_em(self, x, y):
        for tipo, (x1, y1, x2, y2), valor in reversed(self.alvos):
            if x1 <= x <= x2 and y1 <= y <= y2:
                return tipo, valor
        return None

    def chave_realce(self, alvo):
        if alvo is None:
            return None
        tipo, valor = alvo
        if tipo == 'linha':
            return ('linha', id(valor))
        if tipo == 'cartao' and valor == self.indice and self.grupos[valor]['tipo'] != 'sem':
            return ('cartao', valor)
        if tipo == 'seta':
            return ('seta', valor)
        return None

    def definir_sobre(self, chave):
        if chave != self.sobre:
            self.sobre = chave
            self.animar()

    def mover(self, event):
        if self.arraste:
            return
        alvo = self.alvo_em(event.x, event.y)
        self.definir_sobre(self.chave_realce(alvo))
        clicavel = alvo is not None and not (alvo[0] == 'cartao' and alvo[1] == self.indice
                                             and self.grupos[alvo[1]]['tipo'] == 'sem')
        cursor = 'hand2' if clicavel else ''
        if str(self.cget('cursor')) != cursor:
            self.configure(cursor=cursor)

    def pressionar(self, event):
        self.focus_set()
        _, pontos_y, _ = self.faixa()
        self.arraste = None
        self.toque = dict(x=event.x, pos=self.pos, tempo=time.perf_counter(), faixa=event.y < pontos_y - 8,
                          amostras=[(time.perf_counter(), event.x)])

    def arrastar(self, event):
        toque = getattr(self, 'toque', None)
        if not toque or not toque['faixa'] or not self.grupos:
            return
        dx = event.x - toque['x']
        if self.arraste is None and abs(dx) < 6:
            return
        if self.arraste is None:
            self.arraste = True
            self.configure(cursor='fleur')
        _, _, _, passo = self.medidas()
        pos = toque['pos'] - dx / passo
        ultimo = len(self.grupos) - 1
        # Resistência elástica além das pontas.
        if pos < 0:
            pos = -(1 - 1 / (1 - pos * .8)) / .8 * .5
        elif pos > ultimo:
            excesso = pos - ultimo
            pos = ultimo + (1 - 1 / (1 + excesso * .8)) / .8 * .5
        self.pos = pos
        self.pos_t0 = None
        toque['amostras'] = (toque['amostras'] + [(time.perf_counter(), event.x)])[-5:]
        self.animar()

    def soltar(self, event):
        toque = getattr(self, 'toque', None)
        self.toque = None
        if self.arraste:
            self.arraste = None
            self.configure(cursor='')
            _, _, _, passo = self.medidas()
            amostras = toque['amostras'] if toque else []
            velocidade = 0.0
            if len(amostras) >= 2 and amostras[-1][0] > amostras[0][0]:
                velocidade = -(amostras[-1][1] - amostras[0][1]) / (amostras[-1][0] - amostras[0][0]) / passo
            destino = round(self.pos + limitar(velocidade * .18, -1, 1))
            self.ir_para(destino)
            return
        alvo = self.alvo_em(event.x, event.y)
        if alvo is None:
            return
        tipo, valor = alvo
        if tipo == 'linha':
            valor['item']['abrir']()
        elif tipo in ('cartao', 'ponto'):
            if valor == self.indice and tipo == 'cartao':
                self.acionar(valor)
            else:
                self.ir_para(valor)
        elif tipo == 'seta':
            self.ir_para(self.indice + valor)

    def passo_continuo(self, direcao):
        agora = time.perf_counter()
        if agora - self.ultimo_passo < .22:
            return
        self.ultimo_passo = agora
        self.ir_para(self.indice + direcao)

    def roda_horizontal(self, event):
        if event.delta:
            self.passo_continuo(-1 if event.delta > 0 else 1)
        return 'break'

    def gesto(self, event):
        horizontal, vertical = self.tk.call('::tk::PreciseScrollDeltas', event.delta)
        if abs(horizontal) <= abs(vertical):
            return None
        self.acumulado += -horizontal
        if abs(self.acumulado) >= 36:
            self.passo_continuo(1 if self.acumulado > 0 else -1)
            self.acumulado = 0.0
        return 'break'


class AlternadorModo(tk.Canvas):
    """Segmentado Lista | Cartões; a pílula desliza até o lado escolhido."""
    OPCOES = (('lista', 'Lista', 'list'), ('cartao', 'Cartões', 'card'))

    def __init__(self, parent, modo, ao_trocar):
        self.fundo = fundo(parent)
        super().__init__(parent, width=236, height=48, bg=self.fundo, highlightthickness=0, bd=0,
                         takefocus=True, cursor='hand2')
        self.modo = modo if modo in ('lista', 'cartao') else 'lista'
        self.ao_trocar = ao_trocar
        self.pos = float([o[0] for o in self.OPCOES].index(self.modo))
        self.focado = False
        self.movimento = Animacao(self)
        self.icones = {(nome, cor): ImageTk.PhotoImage(desenhar(nome, 18, cor), master=self)
                       for _, _, nome in self.OPCOES for cor in (TEXT, BG)}
        self.bind('<Configure>', lambda e: self.desenhar())
        self.bind('<ButtonRelease-1>', self.clicar)
        self.bind('<FocusIn>', lambda e: self.definir_foco(True))
        self.bind('<FocusOut>', lambda e: self.definir_foco(False))
        for tecla in ('<Left>', '<Right>', '<space>', '<Return>'):
            self.bind(tecla, self.tecla)

    def definir_foco(self, valor):
        self.focado = valor
        self.desenhar()

    def desenhar(self):
        self.delete('all')
        w, h = int(self['width']), int(self['height'])
        forma(self, 2, 4, w - 2, h - 4, (h - 8)/2, fill=misturar(SURFACE, BG, .2),
              outline=TEXT if self.focado else EDGE, width=2 if self.focado else 1)
        segmento = (w - 12) / 2
        x = 6 + self.pos * segmento
        forma(self, x, 8, x + segmento, h - 8, (h - 16)/2, TEXT)
        for i, (_, rotulo, icone) in enumerate(self.OPCOES):
            proximidade = max(0, 1 - abs(i - self.pos))
            cor = misturar(TEXT, BG, proximidade)
            cx = 6 + segmento * (i + .5)
            self.create_image(cx - 26, h/2, image=self.icones[(icone, BG if proximidade > .5 else TEXT)])
            self.create_text(cx - 12, h/2, text=rotulo, anchor='w', fill=cor, font=(fonte.FAMILIA, 10, 'bold'))

    def trocar(self, modo):
        if modo == self.modo:
            return
        self.modo = modo
        origem, destino = self.pos, float([o[0] for o in self.OPCOES].index(modo))

        def quadro(t):
            self.pos = origem + (destino - origem) * t
            if self.winfo_exists():
                self.desenhar()
        # A pílula começa a andar antes de a área trocar de conteúdo.
        # Mesma duração da névoa sobre o conteúdo: a tela só para para montar com a pílula já no lugar.
        self.movimento.iniciar(quadro, CURTO, curva=PADRAO)
        self.ao_trocar(modo)

    def clicar(self, event):
        if 0 <= event.y <= self.winfo_height():
            self.trocar('lista' if event.x < self.winfo_width() / 2 else 'cartao')

    def tecla(self, event):
        if event.keysym == 'Left':
            self.trocar('lista')
        elif event.keysym == 'Right':
            self.trocar('cartao')
        else:
            self.trocar('cartao' if self.modo == 'lista' else 'lista')
        return 'break'


class CampoCartao(Frame):
    """Cartão opcional da compra ou assinatura; a amostra acompanha a escolha."""
    def __init__(self, parent, cartoes, atual=None):
        super().__init__(parent)
        self.opcoes = [(None, 'Sem cartão', SEM_CARTAO)] + [
            (c['id'], c['nome'], CORES_CARTAO.get(c['cor'], SEM_CARTAO)) for c in cartoes]
        try:
            atual = int(atual) if atual not in (None, '') else None
        except (TypeError, ValueError):
            atual = None
        indice = next((i for i, o in enumerate(self.opcoes) if o[0] == atual), 0)
        self.combo = Combobox(self, values=[o[1] for o in self.opcoes], state='readonly',
                              style='Pill.TCombobox', width=22)
        self.combo.current(indice)
        self.combo.pack(side='left', fill='x', expand=True)
        self.amostra = tk.Canvas(self, width=66, height=42, bg=fundo(self), highlightthickness=0, bd=0)
        self.amostra.pack(side='left', padx=(12, 0))
        self.cor_exibida = self.opcoes[indice][2]
        self.movimento = Animacao(self.amostra)
        self.combo.bind('<<ComboboxSelected>>', lambda e: self.mudou(), add='+')
        self.pintar(self.cor_exibida)

    def pintar(self, cor):
        self.amostra.delete('all')
        forma(self.amostra, 4, 7, 62, 35, 6, fill=cor, outline='')
        forma(self.amostra, 11, 15, 21, 23, 2, fill=misturar(cor, '#fff1cf', .55), outline='')

    def mudou(self):
        origem, destino = self.cor_exibida, self.opcoes[max(0, self.combo.current())][2]
        def quadro(t):
            self.cor_exibida = misturar(origem, destino, t)
            self.pintar(self.cor_exibida)
        self.movimento.iniciar(quadro, .22)

    def get(self):
        identificador = self.opcoes[max(0, self.combo.current())][0]
        return '' if identificador is None else str(identificador)


def vence_no_dia(cartao):
    return f'vence dia {cartao["vencimento"]}' if cartao['vencimento'] else 'sem vencimento'


def cartao_e_dia(cartoes, identificador):
    """Nome do cartão e, quando definido, o dia que vale para a compra."""
    c = next((c for c in cartoes if c['id'] == identificador), None)
    return 'Sem cartão' if c is None else c['nome'] + (' · ' + vence_no_dia(c) if c['vencimento'] else '')


def nome_cartao(cartoes, identificador):
    return next((c['nome'] for c in cartoes if c['id'] == identificador), 'Sem cartão')


def formulario_cartao(app, identificador=None, depois=None, voltar=None):
    """Cadastro e edição: nome, cor e uma prévia ao vivo do cartão."""
    banco = app.banco.cartoes
    r = banco.obter(identificador) if identificador is not None else None
    corpo = app.abrir_folha('Editar cartão' if r else 'Novo cartão', voltar=voltar)
    usadas = {c['cor'] for c in banco.listar()}
    estado = dict(nome=r['nome'] if r else '',
                  cor=r['cor'] if r else next((c for c in CORES_CARTAO if c not in usadas), 'Lavanda'))
    estado['exibida'] = CORES_CARTAO[estado['cor']]

    previa = tk.Canvas(corpo, width=380, height=250, bg=BG, highlightthickness=0, bd=0)
    previa.pack(anchor='center', pady=(0, 18))
    movimento = Animacao(previa)
    escala = [1.0]

    grade = Frame(corpo)
    dia = Combobox(grade, values=[SEM_DIA] + [str(d) for d in range(1, 32)], state='readonly', justify='center',
                   style='Pill.TCombobox', width=22)
    dia.set(str(r['vencimento']) if r and r['vencimento'] else SEM_DIA)

    def pintar():
        previa.delete('all')
        grupo = dict(tipo='cartao', nome=estado['nome'].strip() or 'Nome do cartão', cor=estado['exibida'],
                     resumo=f'Vence dia {dia.get()}' if dia.get().isdigit() else 'Prévia')
        previa.create_oval(70, 212, 310, 232, fill=SOMBRA, outline='')
        desenhar_cartao(previa, 190, 122, 320 * escala[0], grupo)

    def trocar_cor(nome):
        origem, destino = estado['exibida'], CORES_CARTAO[nome]
        estado['cor'] = nome
        for chave, amostra in amostras.items():
            amostra.desenhar(chave == nome)

        def quadro(t):
            estado['exibida'] = misturar(origem, destino, suave(t))
            escala[0] = 1 + .045 * (1 - abs(2 * t - 1))
            pintar()
        movimento.iniciar(quadro, .32)

    grade.pack(fill='x')
    grade.columnconfigure(0, minsize=210)
    grade.columnconfigure(1, weight=1)
    texto(grade, 'Nome do cartão', size=12, bold=True).grid(row=0, column=0, sticky='w', padx=(0, 20), pady=10)
    campo = ttk.Entry(grade, justify='center', style='Pill.TEntry')
    campo.insert(0, estado['nome'])
    campo.grid(row=0, column=1, sticky='ew', pady=10)

    def digitou(event=None):
        estado['nome'] = campo.get()[:40]
        pintar()
    campo.bind('<KeyRelease>', digitou)
    texto(grade, 'Dia do vencimento', size=12, bold=True).grid(row=1, column=0, sticky='nw', padx=(0, 20), pady=(16, 10))
    vencimento = Frame(grade)
    vencimento.grid(row=1, column=1, sticky='ew', pady=10)
    dia.pack(in_=vencimento, fill='x')
    dia.lift()
    dia.bind('<<ComboboxSelected>>', lambda e: pintar(), add='+')
    texto(vencimento, 'Vale para as parcelas em aberto de todas as compras deste cartão.', size=9, muted=True,
          wraplength=300, justify='center').pack(anchor='center', pady=(4, 0))
    texto(grade, 'Cor', size=12, bold=True).grid(row=2, column=0, sticky='nw', padx=(0, 20), pady=(18, 10))
    paleta = Frame(grade)
    paleta.grid(row=2, column=1, sticky='w', pady=10)
    amostras = {}
    for i, nome in enumerate(CORES_CARTAO):
        amostra = Amostra(paleta, nome, trocar_cor)
        amostra.grid(row=i // 6, column=i % 6, padx=4, pady=4)
        amostras[nome] = amostra
        amostra.desenhar(nome == estado['cor'])

    def concluir(novo):
        app.fechar_folha()
        if depois:
            depois(novo)
        if voltar:
            voltar()

    def salvar():
        escolhido = dia.get() if dia.get().isdigit() else ''
        try:
            if r and not confirmar_vencimento(app, banco.impacto(identificador, escolhido), escolhido):
                return
            novo = banco.salvar(campo.get(), estado['cor'], identificador, vencimento=escolhido)
        except (ValueError, sqlite3.Error, OSError) as erro:
            app.erro('Confira o cartão', erro)
            return
        concluir(novo)

    def excluir():
        compras, assinaturas = banco.uso(identificador)
        partes = []
        if compras:
            partes.append(f'{compras} compra' + ('s' if compras > 1 else ''))
        if assinaturas:
            partes.append(f'{assinaturas} assinatura' + ('s' if assinaturas > 1 else ''))
        aviso = (' e '.join(partes) + ' ficarão sem cartão.') if partes else 'Nenhuma compra ou assinatura usa este cartão.'
        from avisos import messagebox
        if not messagebox.askyesno('Excluir cartão', f'Excluir {r["nome"]}?\n{aviso}', parent=app.janela):
            return
        banco.excluir(identificador)
        concluir(None)

    if r:
        Button(app.folha.footer, 'Excluir cartão', excluir, icon='close').pack(side='left')
    Button(app.folha.footer, 'Salvar cartão' if r else 'Cadastrar cartão', salvar, icon='check',
           primary=True).pack(anchor='center')
    pintar()
    campo.focus_set()
    campo.select_range(0, 'end')


def confirmar_vencimento(app, impacto, dia):
    """Mudar o dia mexe em compras já cadastradas: mostra o tamanho disso e guarda uma cópia antes."""
    if not impacto['parcelas']:
        return True
    from avisos import messagebox
    n, compras, vencidas = impacto['parcelas'], impacto['compras'], impacto['vencidas']
    aviso = (f'{n} parcela{"s" if n > 1 else ""} em aberto de {compras} compra{"s" if compras > 1 else ""} '
             f'{"passam" if n > 1 else "passa"} para o dia {dia}. As já pagas não mudam.')
    if vencidas:
        aviso += (f'\n{vencidas} dela{"s" if vencidas > 1 else ""} {"ficam" if vencidas > 1 else "fica"} '
                  f'vencida{"s" if vencidas > 1 else ""}, porque o dia {dia} já passou.')
    if not messagebox.askyesno('Mudar vencimento', aviso, parent=app.janela):
        return False
    app.copia_de_seguranca('antes-vencimento')
    return True


class Amostra(tk.Canvas):
    """Bolinha da paleta; a escolhida ganha um anel que cresce."""
    def __init__(self, parent, nome, escolher):
        super().__init__(parent, width=44, height=44, bg=fundo(parent), highlightthickness=0, bd=0,
                         cursor='hand2', takefocus=True)
        self.nome, self.cor = nome, CORES_CARTAO[nome]
        self.anel = 0.0
        self.movimento = Animacao(self)
        self.bind('<ButtonRelease-1>', lambda e: escolher(nome))
        self.bind('<Return>', lambda e: escolher(nome))
        self.bind('<space>', lambda e: escolher(nome))

    def desenhar(self, escolhida):
        origem, destino = self.anel, 1.0 if escolhida else 0.0

        def quadro(t):
            self.anel = origem + (destino - origem) * t
            self.delete('all')
            if self.anel > .01:
                r = 15 + 6 * self.anel
                disco(self, 22, 22, r + 1, outline=misturar(BG, TEXT, self.anel), width=2)
            r = 14 - 2 * self.anel
            disco(self, 22, 22, r, self.cor)
        self.movimento.iniciar(quadro, .2)


def gerenciar_cartoes(app):
    """Lista de cartões com uso, edição e cadastro."""
    banco = app.banco.cartoes
    corpo = app.abrir_folha('Seus cartões')
    cartoes = banco.listar()
    if not cartoes:
        texto(corpo, 'Nenhum cartão cadastrado.', muted=True).pack(anchor='center', pady=12)
    for c in cartoes:
        linha = Frame(corpo, padding=(4, 8))
        linha.pack(fill='x')
        mini = tk.Canvas(linha, width=74, height=48, bg=fundo(linha), highlightthickness=0, bd=0)
        mini.pack(side='left', padx=(0, 16))
        desenhar_cartao(mini, 37, 24, 70, dict(tipo='cartao', nome='', cor=CORES_CARTAO.get(c['cor'], SEM_CARTAO)))
        textos = Frame(linha)
        textos.pack(side='left', fill='x', expand=True)
        texto(textos, c['nome'], size=14, bold=True).pack(anchor='w')
        texto(textos, vence_no_dia(c).capitalize(), muted=not c['vencimento']).pack(anchor='w')
        compras, assinaturas = banco.uso(c['id'])
        texto(textos, f'{compras} compra{"s" if compras != 1 else ""} · '
                      f'{assinaturas} assinatura{"s" if assinaturas != 1 else ""} · {c["cor"]}',
              muted=True).pack(anchor='w')
        Button(linha, 'Editar', lambda i=c['id']: formulario_cartao(app, i, voltar=lambda: gerenciar_cartoes(app)), icon='edit',
               width=110).pack(side='right')
        tk.Frame(corpo, bg=EDGE, height=1).pack(fill='x')
    Button(app.folha.footer, 'Novo cartão', lambda: formulario_cartao(app, voltar=lambda: gerenciar_cartoes(app)), icon='plus',
           primary=True).pack(anchor='center')
