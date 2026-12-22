"""Aviso que não interrompe: confirma o que acabou de acontecer e oferece desfazer."""
import fonte
import tkinter as tk
import tkinter.font as tkfont
from identidade_ui import cortar
from material_ui import Button, contorno, tintas
from movimento import ENTRADA, LONGO, MEDIO, SAIDA, tween


class AvisoRapido(tk.Canvas):
    """Pílula numa faixa da cor da página, no pé da janela. Sobe, espera e desce sozinha."""
    ALTURA = 56
    MARGEM = 14
    SEGUNDOS = 7

    def __init__(self, janela, mensagem, superficie, acao=None):
        super().__init__(janela, height=self.ALTURA + 2*self.MARGEM, bg=superficie, bd=0, highlightthickness=0)
        self.mensagem = mensagem
        self.tom = tintas(superficie)
        self.medida = tkfont.Font(janela, family=fonte.FAMILIA, size=11, weight='bold')
        self.job = self.botao = None
        self.saindo = False
        self.altura_atual = 0.0
        if acao:
            rotulo, comando = acao
            self.surface_color = self.tom.forte
            self.botao = Button(self, rotulo, lambda: (self.fechar(), comando()), icon='undo', width=136, contornado=True)
        self.place(relx=0, rely=1, relwidth=1, y=self.ALTURA + 2*self.MARGEM, anchor='sw')
        tk.Misc.lift(self)
        self.bind('<Configure>', self.desenhar)
        self.movimento = tween(self, LONGO, self.subir, ENTRADA)
        self.bind('<Enter>', lambda e: self.esperar(None))
        self.bind('<Leave>', lambda e: self.esperar(self.SEGUNDOS / 2))
        self.bind('<Destroy>', lambda e: self.esperar(None) if e.widget is self else None, add='+')
        self.esperar(self.SEGUNDOS)

    def desenhar(self, event):
        self.delete('all')
        reserva = 154 if self.botao else 0
        largura = min(event.width - 40, self.medida.measure(self.mensagem) + 52 + reserva)
        x, meio = (event.width - largura) / 2, self.MARGEM + self.ALTURA/2
        self.create_line(0, 0, event.width, 0, fill=self.tom.borda)
        self.create_polygon(contorno(x, self.MARGEM, x + largura, self.MARGEM + self.ALTURA, self.ALTURA/2),
                            fill=self.tom.forte, outline='')
        self.create_text(x + 26, meio, anchor='w', font=self.medida, fill=self.tom.sobre_forte,
                         text=cortar(self.mensagem, self.medida, largura - 50 - reserva))
        if self.botao:
            self.create_window(x + largura - 16, meio, window=self.botao, anchor='e')

    def subir(self, t):
        self.altura_atual = t
        self.place_configure(y=round((self.ALTURA + 2*self.MARGEM) * (1 - t)))

    def esperar(self, segundos):
        """Recomeça a contagem; com o ponteiro em cima ela fica parada."""
        if self.job:
            self.after_cancel(self.job)
            self.job = None
        if segundos and not self.saindo:
            self.job = self.after(round(segundos * 1000), self.fechar)

    def fechar(self):
        if self.saindo or not self.winfo_exists():
            return
        self.saindo = True
        self.esperar(None)
        self.movimento.cancelar()
        origem = self.altura_atual
        tween(self, MEDIO, lambda t: self.subir(origem * (1 - t)), SAIDA, ao_fim=self.destroy)
