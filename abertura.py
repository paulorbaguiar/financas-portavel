"""Abertura animada: o logo nasce, mostra os cartões e voa para o cabeçalho.

Roteiro (cerca de 4 s; um clique ou qualquer tecla adianta para a saída):

1. Um ponto marfim cai do alto, estica na queda e achata ao quicar.
2. O ponto infla com mola e vira a placa do ícone.
3. A carteira grafite se desdobra a partir do fecho; o fecho dá um "clique".
4. Cinco cartões da paleta saem do bolso em leque, do centro para fora, e
   voltam; só Lavanda e Rosa ficam aparecendo, como no ícone.
5. "finanças" surge letra a letra e o ponto final, Rosa, cai como o fecho caiu.
6. Logo e nome voam em arco até o cabeçalho enquanto a cortina sobe e revela
   o app; quando pousam, coincidem com a marca e o título de verdade.

A geometria vem de ``logo.py``; o tempo, do relógio único de ``movimento.py``
(até 120 Hz). Com "Reduzir movimento" a abertura não acontece.
"""
import time
import tkinter as tk
from tkinter import font as tkfont

import logo
from movimento import existe, reduzido, relogio


class Pincel:
    """Desenha formas de logo.py num Canvas reaproveitando os itens."""

    def __init__(self, canvas, familia=logo.FONTE):
        self.canvas = canvas
        self.familia = familia
        self.itens = {}
        self.fontes = {}
        self.ordem = []

    def fonte(self, tamanho):
        f = self.fontes.get(tamanho)
        if f is None:
            f = self.fontes[tamanho] = tkfont.Font(root=self.canvas, family=self.familia,
                                                   size=tamanho, slant='italic')
        return f

    def medir(self, texto, tamanho):
        return self.fonte(max(1, round(tamanho))).measure(texto)

    def desenhar(self, formas):
        c = self.canvas
        vistos = set()
        ordem = []
        for forma in formas:
            vistos.add(forma.chave)
            ordem.append(forma.chave)
            item = self.itens.get(forma.chave)
            if forma.tipo == 'poligono':
                coords = [v for p in forma.pontos for v in p]
                if item is None:
                    item = c.create_polygon(coords, fill=forma.cor, outline='')
                else:
                    c.coords(item, coords)
                    c.itemconfigure(item, fill=forma.cor, state='normal')
            elif forma.tipo == 'elipse':
                if item is None:
                    item = c.create_oval(*forma.pontos, fill=forma.cor, outline='')
                else:
                    c.coords(item, *forma.pontos)
                    c.itemconfigure(item, fill=forma.cor, state='normal')
            else:
                fonte = self.fonte(forma.tamanho)
                x, y = forma.pontos
                # logo.py posiciona pela linha de base; o Tk ancora pelo fundo da caixa.
                y += fonte.metrics('descent')
                if item is None:
                    item = c.create_text(x, y, text=forma.texto, fill=forma.cor, font=fonte, anchor='sw')
                else:
                    c.coords(item, x, y)
                    c.itemconfigure(item, fill=forma.cor, font=fonte, text=forma.texto, state='normal')
            self.itens[forma.chave] = item
        for chave, item in self.itens.items():
            if chave not in vistos:
                c.itemconfigure(item, state='hidden')
        if ordem != self.ordem:
            for chave in ordem:
                c.tag_raise(self.itens[chave])
            self.ordem = ordem


class Marca(tk.Canvas):
    """O logo parado, do tamanho do cabeçalho. Um clique repete a abertura."""

    def __init__(self, parent, lado=30, bg=logo.FUNDO, ao_clicar=None):
        super().__init__(parent, width=lado + 8, height=lado + 8, bg=bg, highlightthickness=0, bd=0)
        self.lado = lado
        Pincel(self).desenhar(logo.marca((lado + 8) / 2, (lado + 8) / 2, lado))
        if ao_clicar:
            self.configure(cursor='hand2')
            self.bind('<Button-1>', lambda e: ao_clicar())

    def centro(self, referencia):
        """Centro em coordenadas da janela de referência."""
        return (self.winfo_rootx() - referencia.winfo_rootx() + self.winfo_width() / 2,
                self.winfo_rooty() - referencia.winfo_rooty() + self.winfo_height() / 2)


class Abertura:
    """Cobre a janela com um Canvas e toca a coreografia sobre o app.

    destino(): {'marca': (cx, cy, lado), 'nome': (cx, cy, tamanho)} em
    coordenadas da janela, e topo(): altura final da cortina (o cabeçalho).
    ao_fim() roda quando a cortina termina de subir (ou na hora, se não houver
    animação).
    """

    def __init__(self, janela, destino=None, topo=None, ao_fim=None, fundo=logo.FUNDO):
        self.janela = janela
        self.destino = destino
        self.topo = topo
        self.ao_fim = ao_fim
        self.fundo = fundo
        self.canvas = None
        self.chave = None
        self.inicio = None
        self.adiantada = False
        self.terminou = False
        if reduzido(janela):
            self._terminar()
            return
        janela.update_idletasks()
        largura = max(janela.winfo_width(), 400)
        altura = max(janela.winfo_height(), 300)
        self.altura = altura
        self.canvas = tk.Canvas(janela, bg=fundo, highlightthickness=0, bd=0, cursor='arrow')
        self.canvas.place(x=0, y=0, relwidth=1, height=altura)
        tk.Misc.lift(self.canvas)  # Canvas.lift é tag_raise; aqui é a janela
        self.pincel = Pincel(self.canvas)
        self.cena = logo.Coreografia(largura, altura, self.pincel.medir, destino=destino, fundo=fundo)
        self.linha = self.canvas.create_line(0, 0, 0, 0, fill=logo.LINHA, state='hidden')
        self.canvas.bind('<Button-1>', lambda e: self.adiantar())
        # Sem unbind depois: no Tk, unbind com funcid apaga os outros binds da
        # janela. O próprio adiantar() ignora teclas depois do fim.
        janela.bind('<Key>', lambda e: self.adiantar(), add='+')
        self.inicio = time.perf_counter()
        self.quadro(0.0)
        self.chave = relogio(janela).adicionar(self._passo)

    @property
    def ativa(self):
        return not self.terminou

    def adiantar(self):
        """Pula direto para a saída (o voo até o cabeçalho continua animado)."""
        if self.terminou or self.adiantada or self.inicio is None:
            return
        t = time.perf_counter() - self.inicio
        if t < logo.FIM_CENA:
            self.adiantada = True
            self.inicio -= logo.FIM_CENA - t

    def quadro(self, t):
        self.pincel.desenhar(self.cena.quadro(t))
        cortina = self.cena.cortina(t)
        if cortina < 1:
            topo = self.topo() if self.topo else 60
            altura = max(1, round(topo + (self.altura - topo) * cortina))
            self.canvas.place_configure(height=altura)
            largura = self.canvas.winfo_width()
            self.canvas.coords(self.linha, 0, altura - 1, largura, altura - 1)
            self.canvas.itemconfigure(self.linha, state='normal')
            self.canvas.tag_raise(self.linha)

    def _passo(self, agora):
        if self.canvas is None or not existe(self.canvas):
            self._terminar()
            return False
        t = agora - self.inicio
        if t >= logo.DURACAO:
            self.quadro(logo.DURACAO)
            self._terminar()
            return False
        self.quadro(t)
        return True

    def _terminar(self):
        if self.terminou:
            return
        self.terminou = True
        if self.chave is not None:
            relogio(self.janela).remover(self.chave)
            self.chave = None
        if self.canvas is not None:
            try:
                self.canvas.destroy()
            except tk.TclError:
                pass
        if self.ao_fim:
            self.ao_fim()
