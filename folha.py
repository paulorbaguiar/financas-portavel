"""Formulários dentro da janela do app, no lugar de janelas por cima dela.

`Folha` ocupa a área da página (cadastro, edição, cartões). `Faixa` sobe do pé da
página para ações de um ou dois campos, com a lista ainda à vista. Nenhuma das
duas captura o teclado ou o mouse: o menu e os atalhos continuam valendo.
"""
import fonte
import tkinter as tk
from PIL import ImageTk

from icones_ui import desenhar
from material_ui import BG, EDGE, SURFACE, TEXT, Button, Frame, IconButton, RolagemCanvas, Scrollbar, texto
from movimento import ENTRADA, LONGO, MEDIO, SAIDA, reduzido, tween


class Formulario(tk.Frame):
    """O que as duas têm em comum: `body`, `footer`, erro no lugar e fechamento."""

    def iniciar(self, app, titulo, ao_fechar):
        self.app, self.titulo, self.ao_fechar = app, titulo, ao_fechar
        self.voltar_para = None
        self.fechando = False
        self.anterior = app.janela.focus_get()

    def linha_de_erro(self, parent):
        self.erro = texto(parent, '', size=11, bold=True, wraplength=560, justify='left', compound='left')
        self.erro.foto = ImageTk.PhotoImage(desenhar('info', 20, cor=TEXT), master=self)
        return self.erro

    def title(self):
        return self.titulo

    def winfo_exists(self):
        # Durante a saída animada ela ainda existe para o Tk, mas para o app já fechou.
        return 0 if self.fechando else super().winfo_exists()

    def ao_confirmar(self, comando):
        """Enter em qualquer campo confirma; nos botões, aciona o próprio botão."""
        def ligar(widget):
            for filho in widget.winfo_children():
                if not isinstance(filho, Button):
                    filho.bind('<Return>', lambda e: (comando(), 'break')[1])
                    ligar(filho)
        ligar(self.body)

    def cancelar(self):
        if self.fechando:
            return
        if self.ao_fechar:
            self.ao_fechar()
        self.fechar()

    def devolver_foco(self):
        if self.anterior is not None and self.anterior.winfo_exists():
            self.anterior.focus_set()


class Folha(Formulario):
    LARGURA = 836

    def __init__(self, app, titulo, ao_fechar=None):
        super().__init__(app.area_paginas, bg=BG)
        self.iniciar(app, titulo, ao_fechar)
        rodape = Frame(self, surface=SURFACE, padding=(24, 12))
        rodape.pack(side='bottom', fill='x')
        self.linha_de_erro(rodape)
        self.footer = Frame(rodape)
        self.footer.pack(side='bottom', fill='x')
        self.canvas = tk.Canvas(self, bg=BG, highlightthickness=0)
        self.rolagem = RolagemCanvas(self.canvas)
        barra = Scrollbar(self, command=self.rolagem.comando, roda=self.rolagem.roda)
        self.canvas.configure(yscrollcommand=barra.set)
        barra.pack(side='right', fill='y')
        self.canvas.pack(fill='both', expand=True)
        self.body = Frame(self.canvas, padding=(28, 20))
        self.item = self.canvas.create_window(0, 0, window=self.body, anchor='nw')
        self.dx = self.margem = 0
        self.canvas.bind('<Configure>', self.ajustar)
        self.body.bind('<Configure>', self.ajustar)
        self.cabecalho = Frame(self.body)
        self.cabecalho.pack(fill='x', pady=(0, 18))
        self.cabecalho.columnconfigure(1, weight=1)
        IconButton(self.cabecalho, 'Voltar', app.sair_da_folha, 'back').grid(row=0, column=0, padx=(0, 10))
        rotulo = texto(self.cabecalho, titulo, anchor='w', justify='left', wraplength=560)
        rotulo.configure(font=(fonte.SERIFA, 28))
        rotulo.grid(row=0, column=1, sticky='ew')

    def ajustar(self, event=None):
        """Coluna centralizada: campos largos demais ficam difíceis de ler."""
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        largura = min(w, self.LARGURA)
        self.margem = (w - largura) // 2
        self.canvas.itemconfigure(self.item, width=largura)
        self.canvas.coords(self.item, self.margem + self.dx, 0)
        self.canvas.configure(scrollregion=(0, 0, w, max(h, self.body.winfo_reqheight())))

    def deslizar(self, dx):
        self.dx = dx
        self.canvas.coords(self.item, self.margem + dx, 0)

    def mostrar_erro(self, mensagem):
        self.erro.configure(text='  ' + mensagem, image=self.erro.foto)
        self.erro.pack(side='top', anchor='center', pady=(0, 8))

    def fechar(self):
        if self.fechando:
            return
        self.fechando = True
        self.app.folha_fechada(self)
        self.devolver_foco()
        self.destroy()


class Faixa(Formulario):
    LARGA = 1000

    def __init__(self, app, titulo, subtitulo='', nota=''):
        super().__init__(app.area_paginas, bg=SURFACE)
        self.surface_color = SURFACE
        self.iniciar(app, titulo, None)
        tk.Frame(self, bg=EDGE, height=1).pack(fill='x')
        self.grade = Frame(self, padding=(28, 14))
        self.grade.pack(fill='x')
        self.textos = Frame(self.grade)
        rotulo = texto(self.textos, titulo)
        rotulo.configure(font=(fonte.SERIFA, 20))
        rotulo.pack(anchor='w')
        self.subtitulo = texto(self.textos, subtitulo, size=11, justify='left')
        self.subtitulo.pack(anchor='w', pady=(2, 0))
        self.nota = texto(self.textos, nota, muted=True, justify='left')
        self.nota.pack(anchor='w', pady=(2, 0))
        self.linha_de_erro(self.textos)
        self.textos.bind('<Configure>', self.quebrar)
        self.body = Frame(self.grade)
        self.footer = Frame(self.grade)
        IconButton(self.footer, 'Fechar', app.sair_da_folha, 'close').pack(side='right', padx=(6, 0))
        self.larga = None
        self.visivel = 1.0 if reduzido(self) else 0.0
        self.assentada = False
        self.bind('<Configure>', self.adaptar)
        self.place(relx=0, rely=1, relwidth=1, anchor='sw')
        self.after_idle(self.entrar)

    def adaptar(self, event=None):
        if event is not None and event.widget is not self:
            return
        largura = self.winfo_width()
        larga = largura >= self.LARGA
        if larga != self.larga:
            self.larga = larga
            for coluna in range(3):
                self.grade.columnconfigure(coluna, weight=0)
            self.grade.columnconfigure(0, weight=1)
            self.textos.grid(row=0, column=0, columnspan=1 if larga else 2, sticky='ew', padx=(0, 20 if larga else 0))
            self.body.grid(row=0 if larga else 1, column=1 if larga else 0, sticky='ew', pady=0 if larga else (6, 0))
            self.footer.grid(row=0 if larga else 1, column=2 if larga else 1, sticky='e', pady=0 if larga else (6, 0))
        self.posicionar()

    def quebrar(self, event):
        for rotulo in (self.subtitulo, self.nota, self.erro):
            rotulo.configure(wraplength=max(160, event.width - 4))

    def posicionar(self, t=None):
        if t is not None:
            self.visivel = t
        self.place_configure(y=round(self.winfo_reqheight() * (1 - self.visivel)))
        if self.assentada and not self.fechando:
            self.app.reservar_pe(self.winfo_reqheight())

    def entrar(self):
        if not self.winfo_exists():
            return
        def assentar():
            self.assentada = True
            self.posicionar(1.0)
        self.movimento = tween(self, LONGO, self.posicionar, ENTRADA, ao_fim=assentar)

    def mostrar_erro(self, mensagem):
        self.erro.configure(text='  ' + mensagem, image=self.erro.foto)
        self.nota.pack_forget()
        self.erro.pack(anchor='w', pady=(4, 0))

    def fechar(self):
        if self.fechando:
            return
        self.fechando = True
        self.app.folha_fechada(self)
        self.devolver_foco()
        if getattr(self, 'movimento', None):
            self.movimento.cancelar()
        origem = self.visivel
        tween(self, MEDIO, lambda t: self.posicionar(origem * (1 - t)), SAIDA, ao_fim=self.destroy)
