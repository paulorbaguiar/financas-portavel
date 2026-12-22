"""Tema creme para Tkinter: superfícies planas, controles e estados compartilhados.

O efeito é desenhado localmente: não depende de transparência da janela nem
captura o desktop. Os controles ttk mantêm edição, seleção e teclado nativos.
"""
import fonte
import math
import tkinter as tk
import time
import subprocess
from collections import OrderedDict
from tkinter import ttk
from functools import lru_cache
from io import BytesIO
from PIL import Image, ImageDraw, ImageTk, ImageOps, ImageChops

from acentos import contraste, tinta
from icones_ui import desenhar, icone_da_acao
from movimento import (tween, cubica, Mola, ENTRADA, SAIDA, PADRAO, MOLA_FIRME, LONGO,
                       misturar as misturar_cor, reduzido, palco, depois)

# Paleta compartilhada: creme, tinta e acentos suaves.
BG = '#222222'
SURFACE = '#292928'
TEXT = '#f5f1ea'
MUTED = '#c6bfb5'
EDGE = '#4b4844'
INSET = '#302f2e'
HOVER = '#41403d'
SELECTED = '#494641'
PINK = '#4b4844'
YELLOW = '#614837'
BLUE = '#35495e'
GREEN = '#345044'
ACCENTS = (SURFACE, SURFACE, SURFACE, SURFACE)
NAV = '#373633'
NAV_TEXT = TEXT


ARCO = tuple((math.cos(k*math.pi/24), math.sin(k*math.pi/24)) for k in range(13))


def contorno(x1, y1, x2, y2, r):
    """Pontos de um retângulo com cantos em arco de verdade. O polígono suavizado do Tk
    só curva metade do raio pedido, e as pílulas saíam quadradas."""
    r = max(0, min(r, (x2-x1)/2, (y2-y1)/2))
    pontos = []
    for cx, cy, a, b in ((x2-r, y1+r, 1, 0), (x2-r, y2-r, 0, 1), (x1+r, y2-r, -1, 0), (x1+r, y1+r, 0, -1)):
        # (a, b) gira o quarto de círculo: topo-direita, base-direita, base-esquerda, topo-esquerda.
        for c, s in ARCO:
            dx, dy = (s, -c) if a == 1 else (c, s) if b == 1 else (-s, c) if a == -1 else (-c, -s)
            pontos += (cx + r*dx, cy + r*dy)
    return pontos


class Animacao:
    """Um efeito por vez em um widget: retomar parte do estado atual, sem filas.

    Os quadros vêm do relógio único da janela (movimento.py), então botões,
    linhas e janelas que animam juntos avançam no mesmo instante.
    """
    def __init__(self, widget):
        self.widget=widget
        self.efeito=None
        widget.bind('<Destroy>',self.destruir,add='+')

    @property
    def job(self):
        return self.efeito if self.efeito is not None and self.efeito.ativo else None

    def destruir(self,event):
        if event.widget==self.widget: self.cancelar()

    def cancelar(self):
        if self.efeito is not None:
            self.efeito.cancelar()
            self.efeito=None

    def iniciar(self,aplicar,duracao=0.12,curva=cubica,atraso=0.0,ao_fim=None):
        self.cancelar()
        self.efeito=tween(self.widget,duracao,aplicar,curva,atraso=atraso,ao_fim=ao_fim)


def aparecer(window, subir=0, duracao=0.24, posicao=None):
    """Opacidade da janela inteira e, opcionalmente, uma subida curta com mola.

    posicao=(x,y) é onde a janela deve pousar; ela começa subir px abaixo.
    Não recalcula layout a cada quadro: só alpha e posição da janela.
    """
    movimento=getattr(window,'_aparecer',None)
    if movimento is None:
        movimento=window._aparecer=Animacao(window)
    try:
        window.attributes('-alpha',0.0)
    except tk.TclError:
        movimento.cancelar()
        return
    if not subir: posicao=None
    def quadro(t):
        try:
            window.attributes('-alpha',min(1.0,ENTRADA(min(1.0,t*1.6))))
            if posicao:
                x,y=posicao
                window.geometry(f'+{x}+{round(y+subir*(1-MOLA_FIRME(t)))}')
        except tk.TclError:
            movimento.cancelar()
    movimento.iniciar(quadro,duracao,curva=lambda t:t)


def sumir(window, ao_fim, descer=10, duracao=0.16):
    """Saída: a janela desce um pouco enquanto some; ao_fim() destrói."""
    movimento=getattr(window,'_aparecer',None)
    if movimento is None:
        movimento=window._aparecer=Animacao(window)
    try:
        alpha=float(window.attributes('-alpha'))
        _,_,resto=window.geometry().partition('+')
        x,_,y=resto.partition('+')
        x,y=int(x),int(y)
    except (ValueError,tk.TclError):
        ao_fim();return
    def quadro(t):
        try:
            window.attributes('-alpha',alpha*(1-t))
            if descer:
                window.geometry(f'+{x}+{round(y+descer*t)}')
        except tk.TclError:
            pass
    movimento.iniciar(quadro,duracao,curva=SAIDA,ao_fim=ao_fim)


class Combobox(ttk.Combobox):
    """Lista nativa com entrada discreta; preserva teclado, seleção e modalidade."""
    def __init__(self,parent,**kwargs):
        super().__init__(parent,**kwargs)
        self.movimento=Animacao(self)
        self.popdown=None
        # O Tk usa um menu nativo no macOS, sem uma janela de lista para animar.
        if self.tk.call('tk','windowingsystem') != 'aqua':
            self.map_command=self.register(self.exibir_lista)
            self.configure(postcommand=self.preparar_lista)

    def preparar_lista(self):
        self.movimento.cancelar()
        self.popdown=self.tk.call('ttk::combobox::PopdownWindow',self)
        self.tk.call('bind',self.popdown,'<Map>',self.map_command)
        self.tk.call('wm','attributes',self.popdown,'-alpha',0.0)

    def exibir_lista(self):
        def frame(t):
            if self.tk.call('winfo','exists',self.popdown):
                self.tk.call('wm','attributes',self.popdown,'-alpha',t)
        self.movimento.iniciar(frame,0.10)


def foto_superficie(widget,w,h,background,color=SURFACE):
    # Imagens Tk também são reutilizadas: evita transferir o mesmo bitmap novamente.
    root=widget._root()
    if not hasattr(root,'_surface_cache'): root._surface_cache=OrderedDict()
    cache=root._surface_cache
    chave=(w,h,background,color)
    if chave not in cache:
        cache[chave]=ImageTk.PhotoImage(superficie(w,h,background=background,color=color),master=root)
        if len(cache)>64: cache.popitem(last=False)
    cache.move_to_end(chave)
    return cache[chave]


def fundo(widget):
    """Busca a superfície mais próxima, evitando retângulos de outra cor nos cards."""
    while widget is not None:
        if hasattr(widget, 'surface_color'):
            return widget.surface_color
        try:
            return widget.cget('background')
        except tk.TclError:
            widget = widget.master
    return BG


class Tintas:
    """As cores do que vive sobre uma superfície: texto, texto suave, linhas e botões."""
    def __init__(self, superficie):
        self.superficie = superficie
        if superficie in (BG, SURFACE, INSET, HOVER):
            self.texto, self.suave, self.borda = TEXT, MUTED, EDGE
            self.botao, self.realce = INSET, HOVER
            self.forte, self.sobre_forte, self.forte_realce = TEXT, BG, '#dcd4c9'
            return
        # Página ou carta na cor da compra: tudo sai da tinta legível sobre ela.
        escura = tinta(superficie)
        self.texto = TEXT if escura == '#ffffff' and contraste(TEXT, superficie) >= 4.5 else escura
        mistura = .30
        while mistura > 0 and contraste(misturar_cor(self.texto, superficie, mistura), superficie) < 4.5:
            mistura -= .05
        self.suave = misturar_cor(self.texto, superficie, max(0, mistura))
        self.borda = misturar_cor(superficie, self.texto, .22)
        # Botões e realces se afastam da tinta, para o rótulo nunca perder contraste.
        oposto = '#ffffff' if contraste(self.texto, '#ffffff') > contraste(self.texto, '#000000') else '#000000'
        self.botao = misturar_cor(superficie, oposto, .24)
        self.realce = misturar_cor(superficie, oposto, .42)
        self.forte, self.sobre_forte = self.texto, superficie
        self.forte_realce = misturar_cor(self.texto, '#000000' if oposto == '#ffffff' else '#ffffff', .6)


@lru_cache(maxsize=256)
def tintas(superficie):
    return Tintas(superficie)


class Frame(ttk.Frame):
    def __init__(self, parent, surface=None, **kwargs):
        self.surface_color = surface or fundo(parent)
        nome = 'Material' + self.surface_color[1:] + '.TFrame'
        style = ttk.Style(parent)
        if style.lookup(nome,'background') != self.surface_color:
            style.configure(nome, background=self.surface_color)
        super().__init__(parent, style=nome, **kwargs)


def aplicar(root):
    root.movimento_reduzido=False
    if root.tk.call('tk','windowingsystem')=='aqua':
        try:
            ajuste=subprocess.run(['/usr/bin/defaults','read','com.apple.universalaccess','reduceMotion'],
                capture_output=True,text=True,timeout=.5,check=False)
            root.movimento_reduzido=ajuste.stdout.strip().lower() in ('1','true','yes')
        except (OSError,subprocess.TimeoutExpired):
            pass
    root.configure(bg=BG)
    fonte.escolher(root)
    root.option_add('*Font', (fonte.FAMILIA, 10))
    root.option_add('*TCombobox*Listbox.background', INSET)
    root.option_add('*TCombobox*Listbox.foreground', TEXT)
    root.option_add('*TCombobox*Listbox.selectBackground', SELECTED)
    root.option_add('*TCombobox*Listbox.selectForeground', TEXT)
    style = ttk.Style(root)
    style.theme_use('clam')
    style.configure('.', background=BG, foreground=TEXT, font=(fonte.FAMILIA,10))
    style.configure('TFrame', background=BG)
    style.configure('TLabel', background=BG, foreground=TEXT)
    style.configure('TLabelframe', background=BG, bordercolor=EDGE, relief='flat')
    style.configure('TLabelframe.Label', background=BG, foreground=MUTED)
    for name in ('TEntry','TCombobox','TSpinbox'):
        style.configure(name, fieldbackground=INSET, background=BG, foreground=TEXT,
                        arrowcolor=TEXT, bordercolor=EDGE, lightcolor=INSET, darkcolor=INSET,
                        insertcolor=TEXT, padding=7)
        style.map(name,fieldbackground=[('readonly',INSET)],foreground=[('readonly',TEXT)],
                  bordercolor=[('focus',MUTED)])
    style.configure('TButton',padding=(14,9),background=BG,foreground=TEXT,bordercolor=EDGE)
    style.map('TButton',background=[('pressed',INSET),('active',HOVER)])
    style.configure('Treeview',background=INSET,fieldbackground=INSET,foreground=TEXT,rowheight=36,borderwidth=0)
    style.configure('Treeview.Heading',background=BG,foreground=MUTED,padding=10)
    style.map('Treeview',background=[('selected',SELECTED)],foreground=[('selected',TEXT)])
    for orient in ('Vertical','Horizontal'):
        style.configure(orient+'.TScrollbar',background=EDGE,troughcolor=BG,arrowcolor=MUTED,borderwidth=0)
    style.configure('TProgressbar',troughcolor=INSET,background=MUTED,borderwidth=0)
    controles_modernos(root,style)
    # Map ocorre quando o Windows já criou a janela; dispensa callbacks pendentes.
    root.bind('<Map>',lambda event: barra_escura(root) if event.widget==root else None,add='+')


def barra_escura(window):
    try:
        import ctypes
        from ctypes import wintypes
        user = ctypes.windll.user32
        user.GetAncestor.argtypes = [wintypes.HWND,wintypes.UINT]
        user.GetAncestor.restype = wintypes.HWND
        hwnd = user.GetAncestor(window.winfo_id(),2)
        setter = ctypes.windll.dwmapi.DwmSetWindowAttribute
        setter.argtypes = [wintypes.HWND,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD]
        for attr,value in ((20,1),(35,0x222222),(36,0xeaf1f5)):
            v = ctypes.c_uint(value)
            setter(hwnd,attr,ctypes.byref(v),ctypes.sizeof(v))
    except (AttributeError,OSError,tk.TclError):
        pass


@lru_cache(maxsize=96)
def superficie(width, height, pressed=False, background=BG, kind='card', hover=False, focus=False, color=SURFACE):
    """Cartões planos: a cor e o espaço estabelecem a hierarquia."""
    width, height = max(30, width), max(30, height)
    scale = 2
    compact = kind == 'button' or height <= 80
    margin = 4 if compact else 8
    radius = 22
    image = Image.new('RGB', (width*scale, height*scale), background)
    fill = (HOVER if pressed or hover else INSET) if compact else color
    ImageDraw.Draw(image).rounded_rectangle(
        (margin*scale, margin*scale, (width-margin)*scale-1, (height-margin)*scale-1),
        radius*scale, fill=fill, outline=TEXT if focus else None, width=2*scale)
    return image.resize((width,height), Image.Resampling.LANCZOS).convert('RGBA')


class Letreiro(tk.Canvas):
    """Uma linha fixa; nomes maiores percorrem a largura sem alterar o layout."""
    def __init__(self,parent,text,size=18,color=TEXT,family=None,bold=True):
        import tkinter.font as font
        self.font=font.Font(family=family or fonte.FAMILIA,size=size,weight='bold' if bold else 'normal')
        super().__init__(parent,bg=fundo(parent),width=1,
            height=self.font.metrics('linespace')+4,highlightthickness=0,bd=0)
        self.text=' '.join(text.split())
        self.item=self.create_text(0,2,text=self.text,font=self.font,fill=color,anchor='nw')
        bounds=self.bbox(self.item)
        self.text_width=bounds[2]-bounds[0]
        self.left_inset=-bounds[0]
        self.job=None
        self.offset=0.0
        self.direction=1
        self.bind('<Configure>',self.reiniciar)
        self.bind('<Map>',self.reiniciar)
        self.bind('<Unmap>',self.cancelar)
        self.bind('<Destroy>',self.cancelar)

    def cancelar(self,event=None):
        if self.job is not None:
            self.after_cancel(self.job)
            self.job=None

    def reiniciar(self,event=None):
        self.cancelar()
        self.offset=0.0
        self.direction=1
        self.excesso=max(0,self.text_width-self.winfo_width())
        x=self.left_inset if self.excesso else (self.winfo_width()-self.text_width)/2+self.left_inset
        self.coords(self.item,x,2)
        if self.excesso and self.winfo_ismapped():
            self.ultimo=time.monotonic()
            self.pausa_ate=self.ultimo+1.6
            self.job=self.after(1600,self.avancar)

    def avancar(self):
        self.job=None
        agora=time.monotonic()
        delta=min(0.1,agora-self.ultimo)
        self.ultimo=agora
        if agora>=self.pausa_ate:
            # Acelera e desacelera perto das extremidades, sem saltos no retorno.
            distancia=min(self.offset,self.excesso-self.offset)
            velocidade=12+24*min(1,max(0,distancia)/35)
            self.offset=max(0,min(self.excesso,self.offset+self.direction*velocidade*delta))
            self.coords(self.item,self.left_inset-self.offset,2)
            if self.offset in (0,self.excesso):
                self.direction*=-1
                self.pausa_ate=agora+1.6
        self.job=self.after(max(33,round((self.pausa_ate-agora)*1000)),self.avancar)


class Panel(tk.Canvas):
    def __init__(self, parent, padding=24, color=SURFACE, **kwargs):
        self.outer_color = fundo(parent)
        super().__init__(parent, bg=self.outer_color, highlightthickness=0, bd=0, **kwargs)
        # O frame retangular interno precisa ficar além do raio dos cantos.
        self.padding = max(16,padding) + 8
        self.card_color = color
        self.body = Frame(self, surface=color)
        self.window = self.create_window(self.padding, self.padding, window=self.body, anchor='nw')
        self.last_size = None
        self.render_job = None
        self.body.bind('<Configure>', self.fit)
        self.bind('<Configure>', self.layout)

    def fit(self, event=None):
        wanted = self.body.winfo_reqheight() + 2 * self.padding
        if self.winfo_pixels(self.cget('height')) != wanted:
            self.configure(height=wanted)

    def layout(self, event=None):
        w, h = self.winfo_width(), self.winfo_height()
        # A área interna cresce com o card, mantendo seu rodapé na mesma altura.
        self.itemconfigure(self.window, width=max(1, w-2*self.padding), height=max(1, h-2*self.padding))
        if (w, h) == self.last_size:
            return
        if self.render_job:
            self.after_cancel(self.render_job)
        self.render_job=self.after_idle(self.render)

    def render(self):
        self.render_job=None
        w,h=self.winfo_width(),self.winfo_height()
        if (w,h)==self.last_size or w<=1 or h<=1:
            return
        self.last_size = (w, h)
        margem=4 if h<=80 else 8
        x,y=margem,margem
        direita,base=max(x,w-margem),max(y,h-margem)
        raio=min(22,(direita-x)/2,(base-y)/2)
        pontos=(x+raio,y,direita-raio,y,direita,y,direita,y+raio,
                direita,base-raio,direita,base,direita-raio,base,x+raio,base,
                x,base,x,base-raio,x,y+raio,x,y)
        cor=INSET if h<=80 else self.card_color
        if hasattr(self,'superficie_item'):
            self.coords(self.superficie_item,*pontos)
            self.itemconfigure(self.superficie_item,fill=cor)
        else:
            self.superficie_item=self.create_polygon(pontos,smooth=True,splinesteps=24,
                fill=cor,outline='',tags='surface')
            self.tag_lower('surface')

    def destroy(self):
        if self.render_job:
            self.after_cancel(self.render_job)
        super().destroy()


class Button(tk.Canvas):
    def __init__(self, parent, text, command, width=None, icon=None, primary=False, icon_only=False,pill=False,fill=None,ink=None,hover_color=None,contornado=False,so_texto=False):
        import tkinter.font as font
        self.font = font.Font(family=fonte.FAMILIA, size=10, weight='bold')
        self.text, self.command = text, command
        self.icon = icon or icone_da_acao(text)
        self.label = '' if icon_only else text.strip('＋‹› ').strip()
        self.primary = primary
        self.so_texto = so_texto
        self.contornado = contornado  # Ação secundária: a borda, e não o preenchimento, mostra o botão.
        self.pill = pill
        self.surface_color = fundo(parent)
        super().__init__(parent, bg=self.surface_color, highlightthickness=0, bd=0, takefocus=True,
                         width=width or self.font.measure(self.label)+64, height=48, cursor='hand2')
        self.pressed = self.mouse_focus = self.hover = False
        self.draw_state=None
        self.movimento=Animacao(self)
        # Escala física: aproxima ao passar o mouse, afunda no clique e volta quicando.
        self.escala_aplicada=1.0
        self.mola=Mola(self,1.0,self._escalar,rigidez=520,atrito=26)
        # Deslocamento horizontal do ícone/texto (a seta da linha "anda" no hover).
        self.deslocamento_aplicado=0.0
        self.mola_x=Mola(self,0.0,self._deslocar,rigidez=300,atrito=18)
        self.duracao_cor=None
        self.onda=None
        self.custom_fill=fill
        self.custom_hover=hover_color
        self.tintas=tintas(self.surface_color)
        self.cor_atual=fill or (self.tintas.forte if primary else self.tintas.botao)
        self.ink=ink or (self.tintas.sobre_forte if primary else self.tintas.texto)
        self.icon_image = ImageTk.PhotoImage(desenhar(self.icon,cor=self.ink), master=self)
        self.bind('<Configure>', self.draw)
        self.bind('<FocusIn>', self.draw)
        self.bind('<FocusOut>', self.blur)
        self.bind('<Enter>', lambda e: self.realcar(True))
        self.bind('<Leave>', lambda e: self.realcar(False))
        self.bind('<ButtonPress-1>', self.press)
        self.bind('<ButtonRelease-1>', self.release)
        self.bind('<Return>', self.invoke)
        self.bind('<space>', self.invoke)

    def draw(self, event=None):
        w, h = self.winfo_width(), self.winfo_height()
        focused = self.focus_get() == self and not self.mouse_focus
        state=(w,h,self.pressed,self.hover,focused)
        if state==self.draw_state or w<=1 or h<=1: return
        self.draw_state=state
        # Geometria vetorial fixa: hover/clique mudam só a cor, sem gerar bitmaps.
        if not hasattr(self,'surface_item') or self.size!=(w,h):
            self.delete('all')
            if getattr(self,'background_image',None):
                self.create_image(0,0,anchor='nw',image=self.background_image)
            self.size=(w,h)
            pontos=contorno(4,4,w-4,h-4,(h-8)/2)
            self.surface_item=self.create_polygon(pontos,
                fill=self.cor_atual,outline=self.tintas.borda,width=1,tags='corpo')
            total = self.font.measure(self.label) + 28 if self.label else 20
            x = (w-total)/2
            if self.so_texto:
                self.create_text(w/2,h/2,text=self.label,font=self.font,fill=self.ink,tags=('conteudo','corpo'))
            else:
                self.create_image(x+10,h/2,image=self.icon_image,tags=('conteudo','corpo'))
            if self.label and not self.so_texto:
                self.create_text(x+28,h/2,anchor='w',text=self.label,font=self.font,fill=self.ink,tags=('conteudo','corpo'))
            self.escala_aplicada=1.0
            self.deslocamento_aplicado=0.0
            if self.mola.valor!=1.0: self._escalar(self.mola.valor)
            if self.mola_x.valor: self._deslocar(self.mola_x.valor)
        ativo,t=self.hover or self.pressed,self.tintas
        alvo=(t.forte_realce if ativo else t.forte) if self.primary else (t.realce if ativo else t.botao)
        if self.custom_fill:
            alvo=(self.custom_hover or self.custom_fill) if self.hover or self.pressed else self.custom_fill
        self.itemconfigure(self.surface_item,outline=self.tintas.texto if focused else self.tintas.suave if self.contornado else alvo,width=2 if focused else 1)
        self.movimento.cancelar()
        if self.pressed:
            self.cor_atual=alvo
            self.itemconfigure(self.surface_item,fill=alvo)
        else:
            origem=tuple(int(self.cor_atual[i:i+2],16) for i in (1,3,5))
            destino=tuple(int(alvo[i:i+2],16) for i in (1,3,5))
            def pintar(t):
                self.cor_atual='#'+''.join(f'{round(a+(b-a)*t):02x}' for a,b in zip(origem,destino))
                self.itemconfigure(self.surface_item,fill=self.cor_atual)
            duracao=self.duracao_cor or 0.09
            self.duracao_cor=None
            if self.cor_atual!=alvo: self.movimento.iniciar(pintar,duracao,curva=PADRAO if duracao>0.1 else cubica)

    def _escalar(self, valor):
        w,h=self.winfo_width(),self.winfo_height()
        fator=valor/self.escala_aplicada
        if abs(fator-1)>1e-5 and w>1:
            self.scale('corpo',w/2,h/2,fator,fator)
            self.escala_aplicada=valor

    def _deslocar(self, valor):
        delta=valor-self.deslocamento_aplicado
        if abs(delta)>1e-3:
            self.move('conteudo',delta,0)
            self.deslocamento_aplicado=valor

    def empurrar(self, dx):
        """Leva ícone e texto até dx px para o lado, com mola."""
        self.mola_x.ir(dx)

    def surgir(self, atraso=0.0):
        """Entrada em pop: nasce pequeno e cresce até o tamanho com um quique."""
        if reduzido(self): return
        self.mola.parar(0.2)
        depois(self,atraso,lambda:self.mola.ir(self.escala_alvo(),rigidez=300,atrito=15))

    def escala_alvo(self):
        if self.pressed: return 0.94
        return 1.03 if self.hover else 1.0

    def realcar(self, value):
        self.hover = value
        self.draw()
        if not self.pressed:
            self.mola.ir(self.escala_alvo(),rigidez=420,atrito=24)

    def ondular(self, x, y):
        """Onda de toque: nasce no clique e se espalha sem sair da pílula."""
        if not hasattr(self,'surface_item') or reduzido(self): return
        w,h=self.winfo_width(),self.winfo_height()
        r=(h-8)/2
        cx=max(4+r,min(w-4-r,x))
        cy=h/2
        if self.onda is not None:
            self.onda[1].cancelar()
            self.delete(self.onda[0])
        item=self.create_oval(cx,cy,cx,cy,outline='',fill=self.cor_atual,tags='onda')
        self.tag_raise(item,self.surface_item)
        realce=self.ink
        def quadro(t):
            raio=r*0.98*t
            self.coords(item,cx-raio,cy-raio,cx+raio,cy+raio)
            self.itemconfigure(item,fill=misturar_cor(self.cor_atual,realce,0.28*(1-t)))
        def fim():
            if self.winfo_exists(): self.delete(item)
            if self.onda and self.onda[0]==item: self.onda=None
        self.onda=(item,tween(self,0.42,quadro,PADRAO,ao_fim=fim))

    def tingir(self,superficie,fill,ink,hover_color):
        """Acompanha, quadro a quadro, uma superfície que muda de cor, sem redesenhar."""
        self.movimento.cancelar()
        self.surface_color,self.tintas=superficie,tintas(superficie)
        self.custom_fill,self.custom_hover,self.cor_atual=fill,hover_color,fill
        self.configure(bg=superficie)
        if ink!=self.ink:
            self.ink=ink
            self.icon_image=ImageTk.PhotoImage(desenhar(self.icon,cor=ink),master=self)
            for item in self.find_withtag('conteudo'):
                self.itemconfigure(item,**({'image':self.icon_image} if self.type(item)=='image' else {'fill':ink}))
        if hasattr(self,'surface_item'):
            self.itemconfigure(self.surface_item,fill=fill,outline=fill)

    def cores(self,fill,ink,hover_color,animar=False):
        """Atualiza a seleção da navegação sem trocar seu componente."""
        self.movimento.cancelar()
        self.custom_fill,self.custom_hover=fill,hover_color
        if animar and hasattr(self,'surface_item') and not reduzido(self):
            # A cor atravessa até a nova em vez de trocar de uma vez.
            self.duracao_cor=0.32
        else:
            self.cor_atual=fill
        self.ink=ink
        self.icon_image=ImageTk.PhotoImage(desenhar(self.icon,cor=ink),master=self)
        self.draw_state=None
        if hasattr(self,'surface_item'):del self.surface_item
        self.draw()

    def blur(self, event=None):
        self.mouse_focus = False
        self.pressed = False
        self.draw()
        self.mola.ir(self.escala_alvo())

    def press(self, event):
        self.mouse_focus = True
        self.focus_set()
        self.pressed = True
        self.draw()
        self.mola.ir(0.94,rigidez=700,atrito=30)
        self.ondular(event.x,event.y)

    def release(self, event):
        pressed = self.pressed
        self.pressed = False
        self.draw()
        # Solta com um pequeno quique: mola mais frouxa e um empurrão para cima.
        self.mola.ir(self.escala_alvo(),rigidez=360,atrito=13,impulso=0.9 if pressed else 0)
        if pressed and 0 <= event.x < self.winfo_width() and 0 <= event.y < self.winfo_height():
            self.invoke()

    def invoke(self, event=None):
        if event is not None and getattr(event,'keysym','') in ('Return','space'):
            # Pelo teclado também afunda e volta, para o clique ser sentido.
            self.mola.ir(0.94,rigidez=900,atrito=30)
            depois(self,0.07,lambda:self.mola.ir(self.escala_alvo(),rigidez=360,atrito=13))
        self.command()
        return 'break'


class IconButton(Button):
    """Ação compacta com descrição ao passar o mouse ou focar pelo teclado."""
    def __init__(self,parent,text,command,icon,width=52,pill=False,**kwargs):
        super().__init__(parent,text,command,width=width,icon=icon,icon_only=True,pill=pill,**kwargs)
        self.dica=None
        self.dica_job=None
        for evento in ('<Enter>','<FocusIn>'):
            self.bind(evento,self.agendar_dica,add='+')
        for evento in ('<Leave>','<FocusOut>','<ButtonPress-1>','<Unmap>','<Destroy>'):
            self.bind(evento,self.fechar_dica,add='+')

    def agendar_dica(self,event=None):
        self.fechar_dica()
        self.dica_job=self.after(500,self.mostrar_dica)

    def mostrar_dica(self):
        self.dica_job=None
        self.dica=tk.Toplevel(self)
        self.dica.withdraw()
        self.dica.configure(bg=SURFACE)
        self.dica.overrideredirect(True)
        texto(self.dica,self.text).pack(ipadx=10,ipady=6)
        self.dica.update_idletasks()
        limite=min(self.winfo_screenwidth(),self.winfo_toplevel().winfo_rootx()+self.winfo_toplevel().winfo_width()-12)
        x=max(0,min(self.winfo_rootx(),limite-self.dica.winfo_reqwidth()))
        y=min(self.winfo_rooty()+self.winfo_height()+4,self.winfo_screenheight()-self.dica.winfo_reqheight())
        self.dica.geometry(f'{self.dica.winfo_reqwidth()}x{self.dica.winfo_reqheight()}+{x}+{y}')
        aparecer(self.dica,subir=6,duracao=0.22,posicao=(x,y))
        self.dica.deiconify()

    def fechar_dica(self,event=None):
        if self.dica_job is not None:
            self.after_cancel(self.dica_job)
            self.dica_job=None
        if self.dica is not None:
            self.dica.destroy()
            self.dica=None

    def invoke(self,event=None):
        self.fechar_dica()
        return super().invoke(event)


def texto(parent, text='', size=10, bold=False, muted=False, **kwargs):
    return ttk.Label(parent, text=text, background=fundo(parent),
                     foreground=kwargs.pop('foreground', None) or (tintas(fundo(parent)).suave if muted else tintas(fundo(parent)).texto),
                     font=(fonte.FAMILIA, size, 'bold' if bold else 'normal'), **kwargs)


def Icone(parent, nome, tamanho=28):
    """O rótulo mantém uma referência à imagem para o Tk não descartá-la."""
    label = texto(parent)
    label.foto = ImageTk.PhotoImage(desenhar(nome, tamanho, cor=tintas(fundo(parent)).texto), master=parent)
    label.configure(image=label.foto)
    return label


def vincular_rolagem(widget, comando):
    widget.bind('<MouseWheel>', comando, add='+')
    if widget.tk.call('info', 'commands', '::tk::PreciseScrollDeltas'):
        def gesto(event):
            _, vertical = widget.tk.call('::tk::PreciseScrollDeltas', event.delta)
            return comando(event, pixels=-vertical)

        widget.bind('<TouchpadScroll>', gesto, add='+')


class RolagemCanvas:
    """Uma posição de destino por área, inclusive para rodas de alta precisão."""
    def __init__(self, canvas, passo=64):
        self.canvas=canvas
        canvas.configure(yscrollincrement=1)
        self.passo=passo
        self.job=None
        self.destino=0
        self.fracao=0.0
        canvas.bind('<Unmap>',self.cancelar,add='+')
        canvas.bind('<Destroy>',self.cancelar,add='+')

    def cancelar(self,event=None):
        if self.job is not None:
            self.canvas.after_cancel(self.job)
            self.job=None
        self.fracao=0.0

    def comando(self,acao,valor,unidade=None):
        self.cancelar()
        if acao=='moveto':
            self.canvas.yview_moveto(valor)
        else:
            self.canvas.yview_scroll(int(valor)*(self.passo if unidade=='units' else 1),unidade)

    def roda(self,event,*,pixels=None):
        delta=-event.delta*self.passo/120 if pixels is None else pixels
        if not delta:
            return None
        inicio,fim=self.canvas.yview()
        if (delta<0 and inicio<=0) or (delta>0 and fim>=1):
            self.cancelar()
            return None
        atual=round(self.canvas.canvasy(0))
        if pixels is not None or abs(event.delta)<120:
            if self.job is not None:
                self.cancelar()
            self.fracao+=delta
            pixels=int(self.fracao)
            self.fracao-=pixels
            self.canvas.yview_scroll(pixels,'units')
        else:
            if self.job is None or (self.destino-atual)*delta<=0:
                self.cancelar()
                self.destino=atual
            self.destino+=round(delta)
            if self.job is None:
                self.avancar()
        return 'break'

    def avancar(self):
        self.job=None
        atual=round(self.canvas.canvasy(0))
        falta=self.destino-atual
        if falta:
            pixels=(1 if falta>0 else -1)*max(1,round(abs(falta)*0.35))
            self.canvas.yview_scroll(pixels,'units')
            novo=round(self.canvas.canvasy(0))
            if novo not in (atual,self.destino):
                self.job=self.canvas.after_idle(self.agendar_quadro)

    def agendar_quadro(self):
        # Dá ao Tk uma passagem de pintura antes de contar o próximo intervalo.
        self.job=self.canvas.after(12,self.avancar)


class Popup(tk.Toplevel):
    def __init__(self,parent,titulo,ao_fechar=None):
        super().__init__(parent)
        self.withdraw()
        self.title(titulo);self.configure(bg=BG)
        self.transient(parent)
        self.bind('<Map>',lambda e: barra_escura(self) if e.widget==self else None,add='+')
        self.ao_fechar=ao_fechar
        self.fechando=False
        self.anterior=parent.focus_get()
        width=min(840,self.winfo_screenwidth()-80)
        self.initial_width=width
        height=min(780,self.winfo_screenheight()-100)
        self.max_height=height
        self.geometry(f'{width}x{height}+{max(0,parent.winfo_rootx()+40)}+{max(0,parent.winfo_rooty()+30)}')
        self.minsize(min(width,760),min(height,500))
        self.footer=Frame(self,surface=SURFACE,padding=(24,12))
        self.footer.pack(side='bottom',fill='x')
        self.canvas=tk.Canvas(self,bg=BG,highlightthickness=0)
        self.rolagem=RolagemCanvas(self.canvas)
        scroll=Scrollbar(self,command=self.rolagem.comando,roda=self.rolagem.roda)
        self.canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right',fill='y');self.canvas.pack(fill='both',expand=True)
        self.body=Frame(self.canvas,padding=28)
        window=self.canvas.create_window(0,0,window=self.body,anchor='nw')
        self.body.bind('<Configure>',lambda e:self.canvas.configure(scrollregion=self.canvas.bbox('all')))
        self.canvas.bind('<Configure>',lambda e:self.canvas.itemconfigure(window,width=e.width))
        vincular_rolagem(self,self.rolar)
        self.protocol('WM_DELETE_WINDOW',self.cancelar)
        self.bind('<Escape>',lambda e:self.cancelar())
        self.cabecalho=Frame(self.body)
        self.cabecalho.pack(fill='x',pady=(0,22))
        self.cabecalho.columnconfigure(0,minsize=52)
        self.cabecalho.columnconfigure(1,weight=1)
        self.cabecalho.columnconfigure(2,minsize=52)
        texto(self.cabecalho,titulo,size=24,bold=True,anchor='center',justify='center',wraplength=560).grid(row=0,column=1,sticky='ew',pady=8)
        self.exibir_job=self.after_idle(self.exibir)

    def exibir(self):
        self.exibir_job=None
        if not self.winfo_exists(): return
        # Dimensiona o formulário pelo conteúdo; o rodapé permanece fora da rolagem.
        self.update_idletasks()
        height=min(self.max_height,max(500,self.body.winfo_reqheight()+self.footer.winfo_reqheight()))
        # Uma janela ainda oculta pode reportar 1 px; usamos a largura planejada.
        width=max(self.initial_width,self.winfo_width())
        parent=self.master
        x=max(0,min(parent.winfo_rootx()+(parent.winfo_width()-width)//2,self.winfo_screenwidth()-width))
        y=max(0,min(parent.winfo_rooty()+(parent.winfo_height()-height)//2,self.winfo_screenheight()-height-40))
        self.geometry(f'{width}x{height}+{x}+{y}')
        # Sobe 18 px com uma mola firme enquanto aparece.
        aparecer(self,subir=18,duracao=LONGO,posicao=(x,y))
        self.deiconify();barra_escura(self)
        self.grab_set()

    def rolar(self,event,*,pixels=None):
        if event.widget.winfo_class()!='TCombobox':
            self.rolagem.roda(event,pixels=pixels)
        return 'break'

    def cancelar(self):
        if self.fechando: return
        if self.ao_fechar: self.ao_fechar()
        self.fechar()

    def winfo_exists(self):
        # Durante a saída animada a janela ainda existe para o Tk, mas para o app
        # ela já fechou: um novo aviso não deve usá-la como janela-mãe.
        return 0 if self.fechando else super().winfo_exists()

    def fechar(self):
        if self.fechando: return
        if self.exibir_job:
            self.after_cancel(self.exibir_job)
            self.exibir_job=None
        self.fechando=True
        self.grab_release()
        if self.anterior and self.anterior.winfo_exists(): self.anterior.focus_set()
        visivel=self.state()!='withdrawn'
        def destruir():
            try: tk.Toplevel.destroy(self)
            except tk.TclError: pass
        if visivel and not reduzido(self):
            sumir(self,destruir)
        else:
            destruir()


class Scrollbar(tk.Canvas):
    """Indicador discreto, arredondado, com arraste, páginas e teclado."""
    def __init__(self,parent,command,orient='vertical',roda=None):
        self.vertical=orient=='vertical'
        super().__init__(parent,bg=fundo(parent),highlightthickness=0,bd=0,takefocus=True,
                         **({'width':14} if self.vertical else {'height':14}))
        self.command=command;self.first=0.;self.last=1.;self.drag=None;self.hover=False
        # O indicador engrossa e clareia ao ser tocado, com transição curta.
        self.tintas=tintas(fundo(parent))
        self.espessura=6.0;self.cor_indicador=self.tintas.borda;self.movimento=Animacao(self)
        self.bind('<Configure>',self.draw)
        self.bind('<Enter>',lambda e:self.realcar(True));self.bind('<Leave>',lambda e:self.realcar(False))
        self.bind('<FocusIn>',self.draw);self.bind('<FocusOut>',self.draw)
        self.bind('<Button-1>',self.press);self.bind('<B1-Motion>',self.move)
        self.bind('<ButtonRelease-1>',lambda e:self.release())
        for key,delta in [('Up',-1),('Left',-1),('Down',1),('Right',1)]:
            self.bind('<'+key+'>',lambda e,d=delta:self.step(d,'units'))
        self.bind('<Prior>',lambda e:self.step(-1,'pages'));self.bind('<Next>',lambda e:self.step(1,'pages'))
        self.bind('<Home>',lambda e:self.goto(0));self.bind('<End>',lambda e:self.goto(1))
        if roda:
            vincular_rolagem(self,roda)
        else:
            self.bind('<MouseWheel>',lambda e:self.step(-int(e.delta/120),'units'))

    def set(self,first,last):
        first=max(0.,min(1.,float(first)))
        last=max(first,min(1.,float(last)))
        if (first,last)!=(self.first,self.last):
            self.first,self.last=first,last
            self.draw()

    def geometry_thumb(self):
        length=max(1,(self.winfo_height() if self.vertical else self.winfo_width())-8)
        span=self.last-self.first;size=min(length,max(28,length*span));travel=length-size
        return 4+(self.first*travel/(1-span) if span<1 else 0),size,travel,span

    def draw(self,event=None):
        if self.last-self.first>=.99999:
            self.itemconfigure('indicador',state='hidden')
            return
        start,size,_,_=self.geometry_thumb()
        ativo=self.hover or self.drag or self.focus_get()==self
        alvo_cor=self.tintas.suave if ativo else self.tintas.borda
        alvo_espessura=9.0 if ativo else 6.0
        meio=7
        coords=(meio,start+3,meio,start+size-3) if self.vertical else (start+3,meio,start+size-3,meio)
        if not hasattr(self,'indicador'):
            self.indicador=self.create_line(*coords,fill=self.cor_indicador,width=self.espessura,capstyle='round',tags='indicador')
        else:
            self.coords(self.indicador,*coords)
            self.itemconfigure(self.indicador,state='normal')
        if (alvo_cor,alvo_espessura)!=getattr(self,'alvo_visual',None):
            self.alvo_visual=(alvo_cor,alvo_espessura)
            cor0,esp0=self.cor_indicador,self.espessura
            def quadro(t):
                self.cor_indicador=misturar_cor(cor0,alvo_cor,t)
                self.espessura=esp0+(alvo_espessura-esp0)*t
                if self.winfo_exists():
                    self.itemconfigure(self.indicador,fill=self.cor_indicador,width=self.espessura)
            self.movimento.iniciar(quadro,0.18,curva=PADRAO)

    def realcar(self,value):self.hover=value;self.draw()
    def press(self,event):
        self.focus_set()
        start,size,_,span=self.geometry_thumb()
        if span>=.99999:return 'break'
        pos=event.y if self.vertical else event.x
        if start<=pos<=start+size:self.drag=(pos,self.first)
        else:self.command('scroll',-1 if pos<start else 1,'pages')
        self.draw();return 'break'
    def move(self,event):
        if self.drag:
            _,_,travel,span=self.geometry_thumb()
            pos=event.y if self.vertical else event.x
            if travel:self.command('moveto',max(0,min(1-span,self.drag[1]+(pos-self.drag[0])*(1-span)/travel)))
        return 'break'
    def release(self):self.drag=None;self.draw();return 'break'
    def step(self,delta,unit):
        if self.last-self.first<.99999:self.command('scroll',delta,unit)
        return 'break'
    def goto(self,value):self.command('moveto',value);return 'break'


class Progresso(tk.Canvas):
    def __init__(self,parent,maximum,value,color=TEXT):
        super().__init__(parent,bg=fundo(parent),bd=0,height=12,highlightthickness=0)
        self.fracao=max(0,min(1,value/maximum if maximum else 0));self.color=color
        self.bind('<Configure>',self.draw)
    def draw(self,event=None):
        w=max(1,self.winfo_width());s=3
        imagem_fundo=getattr(self,'background_bitmap',None)
        img=imagem_fundo.resize((w*s,12*s)) if imagem_fundo is not None else Image.new('RGB',(w*s,12*s),self.cget('background'))
        d=ImageDraw.Draw(img)
        d.rounded_rectangle((0,2*s,w*s-1,10*s),radius=4*s,fill=INSET)
        if self.fracao>0:
            fill=Image.new('RGB',img.size,self.color)
            mask=Image.new('L',img.size);md=ImageDraw.Draw(mask)
            md.rounded_rectangle((0,2*s,w*s-1,10*s),radius=4*s,fill=255)
            clip=Image.new('L',img.size);ImageDraw.Draw(clip).rounded_rectangle((0,2*s,max(1,round(w*s*self.fracao))-1,10*s),radius=min(4*s,max(1,w*s*self.fracao/2)),fill=255)
            img.paste(fill,(0,0),ImageChops.multiply(mask,clip))
        self.foto=ImageTk.PhotoImage(img.resize((w,12),Image.Resampling.LANCZOS),master=self)
        self.delete('all');self.create_image(0,0,anchor='nw',image=self.foto)


def controles_modernos(root, style):
    """Apenas a pele muda; os campos continuam sendo Entry e Combobox nativos."""
    def campo(border,raio=10):
        scale = 3
        # Cantos transparentes herdam corretamente o fundo do formulário.
        img = Image.new('RGBA', (120*scale, 44*scale))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((scale, scale, 119*scale, 43*scale), radius=raio*scale,
                            fill=INSET, outline=border, width=scale)
        return ImageTk.PhotoImage(img.resize((120,44), Image.Resampling.LANCZOS), master=root)
    normal, focus, hover = campo(EDGE), campo(TEXT), campo(MUTED)
    arrow_img = Image.new('RGBA', (24*3, 20*3))
    ImageDraw.Draw(arrow_img).line((7*3,8*3,12*3,13*3,17*3,8*3), fill=MUTED, width=4, joint='curve')
    arrow = ImageTk.PhotoImage(arrow_img.resize((24,20),Image.Resampling.LANCZOS),master=root)
    root._control_images = (normal, focus, hover, arrow)
    # Nove fatias preservam os cantos quando um campo muda de largura.
    style.element_create('Material.field','image',normal,('focus',focus),('active',hover),border=10,sticky='nsew')
    style.element_create('Material.arrow','image',arrow,sticky='')
    style.layout('TEntry',[('Material.field',{'sticky':'nsew','children':[
        ('Entry.padding',{'sticky':'nsew','children':[('Entry.textarea',{'sticky':'nsew'})]})]})])
    style.layout('TCombobox',[('Material.field',{'sticky':'nsew','children':[
        ('Material.arrow',{'side':'right','sticky':'ns'}),
        ('Combobox.padding',{'sticky':'nsew','children':[('Combobox.textarea',{'sticky':'nsew'})]})]})])
    style.configure('TEntry',padding=(3,5),borderwidth=0,selectbackground=SELECTED,selectforeground=TEXT)
    style.configure('TCombobox',padding=(2,5),borderwidth=0,arrowsize=24)
    pill_normal,pill_focus,pill_hover=campo(EDGE,22),campo(TEXT,22),campo(MUTED,22)
    root._control_images+= (pill_normal,pill_focus,pill_hover)
    style.element_create('Pill.field','image',pill_normal,('focus',pill_focus),('active',pill_hover),border=(22,20,22,20),padding=(20,0),sticky='nsew')
    style.layout('Pill.TEntry',[('Pill.field',{'sticky':'nsew','children':[
        ('Entry.padding',{'sticky':'nsew','children':[('Entry.textarea',{'sticky':'nsew'})]})]})])
    style.layout('Pill.TCombobox',[('Pill.field',{'sticky':'nsew','children':[
        ('Material.arrow',{'side':'right','sticky':'ns'}),
        ('Combobox.padding',{'sticky':'nsew','children':[('Combobox.textarea',{'sticky':'nsew'})]})]})])
    style.configure('Pill.TEntry',padding=(16,5))
    style.configure('Pill.TCombobox',padding=(10,5))
    style.map('TCombobox',background=[('readonly',BG),('focus',BG),('active',BG)])
    style.configure('ComboboxPopdownFrame',background=INSET,borderwidth=1,relief='flat',
                    bordercolor=EDGE,lightcolor=INSET,darkcolor=INSET)
    root.option_add('*TCombobox*Listbox.borderWidth',0)
    root.option_add('*TCombobox*Listbox.highlightThickness',0)
    root.option_add('*TCombobox*Listbox.relief','flat')
    root.option_add('*TCombobox*Listbox.selectBorderWidth',0)
    root.option_add('*TCombobox*Listbox.font',(fonte.FAMILIA,11))
    root.option_add('*TCombobox*Listbox.background',INSET)
    # A lista suspensa é gerenciada pelo Tcl; seu scrollbar também usa o tema.
    scroll_images=[]
    for orient in ('Vertical', 'Horizontal'):
        w,h=(12,30) if orient=='Vertical' else (30,12)
        thumbs=[]
        for color in (EDGE,MUTED):
            img=Image.new('RGB',(w*3,h*3),INSET)
            ImageDraw.Draw(img).rounded_rectangle((3*3,3*3,(w-3)*3,(h-3)*3),radius=3*3,fill=color)
            thumbs.append(ImageTk.PhotoImage(img.resize((w,h),Image.Resampling.LANCZOS),master=root))
        track=ImageTk.PhotoImage(Image.new('RGB',(2,2),INSET),master=root)
        scroll_images.extend([*thumbs,track])
        thumb_name='Material.'+orient+'.thumb'
        track_name='Material.'+orient+'.track'
        style.element_create(thumb_name,'image',thumbs[0],('active',thumbs[1]),('pressed',thumbs[1]),border=6,sticky='nsew')
        style.element_create(track_name,'image',track,sticky='nsew')
        style.layout(orient+'.TScrollbar',[(track_name,{'sticky':'nswe',
                     'children':[(thumb_name,{'expand':'1','sticky':'nswe'})]})])
    root._control_images=(*root._control_images,*scroll_images)
    style.layout('Treeview',[('Treeview.treearea',{'sticky':'nsew'})])
    style.layout('Treeview.Heading',[('Treeheading.cell',{'sticky':'nsew'}),
        ('Treeheading.padding',{'sticky':'nsew','children':[('Treeheading.text',{'sticky':'we'})]})])
    style.configure('Treeview',rowheight=44,borderwidth=0,relief='flat',lightcolor=INSET,darkcolor=INSET,bordercolor=INSET)
    style.configure('Treeview.Heading',background=SURFACE,foreground=TEXT,relief='flat',borderwidth=0,
                    padding=(12,14),font=(fonte.FAMILIA,10,'bold'))
    style.map('Treeview.Heading',background=[('active',HOVER)],relief=[('active','flat'),('pressed','flat')])
