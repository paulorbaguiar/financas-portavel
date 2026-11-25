"""Tema creme para Tkinter: superfícies planas, controles e estados compartilhados.

O efeito é desenhado localmente: não depende de transparência da janela nem
captura o desktop. Os controles ttk mantêm edição, seleção e teclado nativos.
"""
import tkinter as tk
import time
from collections import OrderedDict
from tkinter import ttk
from functools import lru_cache
from io import BytesIO
from PIL import Image, ImageDraw, ImageTk, ImageOps, ImageChops

from icones_ui import desenhar, icone_da_acao

# Paleta compartilhada: creme, tinta e acentos suaves.
BG = '#faf5e7'
SURFACE = '#f0eadc'
TEXT = '#191916'
MUTED = '#625f54'
EDGE = '#c4bda9'
INSET = '#fffcf3'
HOVER = '#e4dcc9'
SELECTED = '#edd0e0'
PINK = '#efb5d6'
YELLOW = '#f4dc69'
BLUE = '#b7cbed'
GREEN = '#a9ba78'
ACCENTS = (PINK, BLUE, YELLOW, GREEN)
NAV = '#151513'
NAV_TEXT = '#faf5e7'


class Animacao:
    """Um único relógio por efeito; retomar parte do estado atual, sem filas."""
    def __init__(self, widget):
        self.widget=widget
        self.job=None
        widget.bind('<Destroy>',self.destruir,add='+')

    def destruir(self,event):
        if event.widget==self.widget: self.cancelar()

    def cancelar(self):
        if self.job:
            self.widget.after_cancel(self.job)
            self.job=None

    def iniciar(self,aplicar,duracao=0.12):
        self.cancelar()
        inicio=time.perf_counter()
        def frame():
            self.job=None
            t=min(1,(time.perf_counter()-inicio)/duracao)
            aplicar(1-(1-t)**3)
            if t<1: self.job=self.widget.after(15,frame)
        frame()


def aparecer(window):
    """Opacidade da janela inteira: não recalcula layout a cada quadro."""
    movimento=getattr(window,'_aparecer',None)
    if movimento is None:
        movimento=window._aparecer=Animacao(window)
    try:
        window.attributes('-alpha',0.0)
        movimento.iniciar(lambda t:window.attributes('-alpha',t),0.12)
    except tk.TclError:
        movimento.cancelar()
        window.attributes('-alpha',1.0)


class Combobox(ttk.Combobox):
    """Lista nativa com entrada discreta; preserva teclado, seleção e modalidade."""
    def __init__(self,parent,**kwargs):
        super().__init__(parent,**kwargs)
        self.movimento=Animacao(self)
        self.popdown=None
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


class Frame(ttk.Frame):
    def __init__(self, parent, surface=None, **kwargs):
        self.surface_color = surface or fundo(parent)
        nome = 'Material' + self.surface_color[1:] + '.TFrame'
        style = ttk.Style(parent)
        if style.lookup(nome,'background') != self.surface_color:
            style.configure(nome, background=self.surface_color)
        super().__init__(parent, style=nome, **kwargs)


def aplicar(root):
    root.configure(bg=BG)
    root.option_add('*Font', ('Segoe UI', 10))
    root.option_add('*TCombobox*Listbox.background', INSET)
    root.option_add('*TCombobox*Listbox.foreground', TEXT)
    root.option_add('*TCombobox*Listbox.selectBackground', SELECTED)
    root.option_add('*TCombobox*Listbox.selectForeground', TEXT)
    style = ttk.Style(root)
    style.theme_use('clam')
    style.configure('.', background=BG, foreground=TEXT, font=('Segoe UI',10))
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
        for attr,value in ((20,0),(35,0xe7f5fa),(36,0x161919)):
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
    def __init__(self,parent,text,size=18,color=TEXT,family='Segoe UI',bold=True):
        import tkinter.font as font
        self.font=font.Font(family=family,size=size,weight='bold' if bold else 'normal')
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
        if int(self.cget('height')) != wanted:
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
    def __init__(self, parent, text, command, width=None, icon=None, primary=False, icon_only=False,pill=False,fill=None,ink=None,hover_color=None):
        import tkinter.font as font
        self.font = font.Font(family='Segoe UI', size=10, weight='bold')
        self.text, self.command = text, command
        self.icon = icon or icone_da_acao(text)
        self.label = '' if icon_only else text.strip('＋‹› ').strip()
        self.primary = primary
        self.pill = pill
        self.surface_color = fundo(parent)
        super().__init__(parent, bg=self.surface_color, highlightthickness=0, bd=0, takefocus=True,
                         width=width or self.font.measure(self.label)+64, height=48, cursor='hand2')
        self.pressed = self.mouse_focus = self.hover = False
        self.draw_state=None
        self.movimento=Animacao(self)
        self.custom_fill=fill
        self.custom_hover=hover_color
        self.cor_atual=fill or (TEXT if primary else INSET)
        self.ink=ink or (NAV_TEXT if primary else TEXT)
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
            x1,y1,x2,y2,r=4,4,w-4,h-4,(h-8)/2
            pontos=(x1+r,y1,x2-r,y1,x2,y1,x2,y1+r,x2,y2-r,x2,y2,
                    x2-r,y2,x1+r,y2,x1,y2,x1,y2-r,x1,y1+r,x1,y1)
            self.surface_item=self.create_polygon(pontos,smooth=True,splinesteps=24,
                fill=self.cor_atual,outline=EDGE,width=1)
            total = self.font.measure(self.label) + 28 if self.label else 20
            x = (w-total)/2
            self.create_image(x+10,h/2,image=self.icon_image,tags='conteudo')
            if self.label:
                self.create_text(x+28,h/2,anchor='w',text=self.label,font=self.font,fill=self.ink,tags='conteudo')
        alvo=('#414139' if self.hover or self.pressed else TEXT) if self.primary else (HOVER if self.hover or self.pressed else INSET)
        if self.custom_fill:
            alvo=(self.custom_hover or self.custom_fill) if self.hover or self.pressed else self.custom_fill
        self.itemconfigure(self.surface_item,outline=TEXT if focused else alvo,width=2 if focused else 1)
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
            if self.cor_atual!=alvo: self.movimento.iniciar(pintar,0.09)

    def realcar(self, value):
        self.hover = value
        self.draw()

    def cores(self,fill,ink,hover_color):
        """Atualiza a seleção da navegação sem trocar seu componente."""
        self.movimento.cancelar()
        self.custom_fill,self.custom_hover=fill,hover_color
        self.cor_atual,self.ink=fill,ink
        self.icon_image=ImageTk.PhotoImage(desenhar(self.icon,cor=ink),master=self)
        self.draw_state=None
        if hasattr(self,'surface_item'):del self.surface_item
        self.draw()

    def blur(self, event=None):
        self.mouse_focus = False
        self.pressed = False
        self.draw()

    def press(self, event):
        self.mouse_focus = True
        self.focus_set()
        self.pressed = True
        self.draw()

    def release(self, event):
        pressed = self.pressed
        self.pressed = False
        self.draw()
        if pressed and 0 <= event.x < self.winfo_width() and 0 <= event.y < self.winfo_height():
            self.invoke()

    def invoke(self, event=None):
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
        self.dica.geometry(f'+{x}+{y}')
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
                     foreground=kwargs.pop('foreground', MUTED if muted else TEXT),
                     font=('Segoe UI', size, 'bold' if bold else 'normal'), **kwargs)


def Icone(parent, nome, tamanho=28):
    """O rótulo mantém uma referência à imagem para o Tk não descartá-la."""
    label = texto(parent)
    label.foto = ImageTk.PhotoImage(desenhar(nome, tamanho, cor=TEXT), master=parent)
    label.configure(image=label.foto)
    return label


class Galeria(Frame):
    def __init__(self,parent,card_size=None):
        super().__init__(parent)
        self.card_size=card_size
        self.cards={}
        self.colunas=0
        self.layout_job=None
        self.layout_state=None
        self.bind('<Configure>',self.agendar)

    def adicionar(self,identificador,card):
        self.cards[identificador]=card
        self.agendar()

    def agendar(self,event=None):
        if self.layout_job is None:
            self.layout_job=self.after_idle(self.layout)

    def layout(self,event=None):
        self.layout_job=None
        n=max(1,self.winfo_width()//(self.card_size[0]+16)) if self.card_size else max(1,min(3,self.winfo_width()//360))
        state=(n,len(self.cards))
        if state==self.layout_state: return
        self.layout_state=state
        if n!=self.colunas:
            for i in range(max(3,n,self.colunas)):
                self.columnconfigure(i,weight=0 if self.card_size else (1 if i<n else 0),uniform='' if self.card_size else ('cards' if i<n else ''))
            self.colunas=n
        for i,card in enumerate(self.cards.values()):
            card.grid(row=i//n,column=i%n,sticky='' if self.card_size else 'nsew',padx=8 if self.card_size else 3,pady=8 if self.card_size else 4)

    def destroy(self):
        if self.layout_job:
            self.after_cancel(self.layout_job)
        super().destroy()


def capa(parent, dados, icone=False):
    # Logos continuam legíveis em uma placa neutra; compras não usam imagens.
    w, h = (64, 64) if icone else (280, 150)
    canvas = tk.Canvas(parent, bg=fundo(parent), width=w, height=h, highlightthickness=0, bd=0)
    canvas.pack(anchor='center', pady=(0, 16))
    tile = Image.new('RGBA', (w*2, h*2))
    ImageDraw.Draw(tile).rounded_rectangle((1, 1, w*2-1, h*2-1), 28,
                                         fill=INSET, outline=EDGE, width=2)
    if dados:
        try:
            with Image.open(BytesIO(dados)) as original:
                logo = ImageOps.contain(original.convert('RGBA'), (w*2-16, h*2-16), Image.Resampling.LANCZOS)
            tile.alpha_composite(logo, ((w*2-logo.width)//2, (h*2-logo.height)//2))
        except (OSError, ValueError):
            dados = None
    if not dados:
        logo = desenhar('repeat', 56, MUTED)
        tile.alpha_composite(logo, ((w*2-56)//2, (h*2-56)//2))
    canvas.foto = ImageTk.PhotoImage(tile.resize((w, h), Image.Resampling.LANCZOS), master=canvas)
    canvas.create_image(0, 0, image=canvas.foto, anchor='nw')
    return canvas


class BlocoCalendario(tk.Canvas):
    """Data em uma superfície compacta de altura fixa, sem painéis aninhados."""
    def __init__(self,parent,data):
        super().__init__(parent,width=1,height=96,bg=fundo(parent),bd=0,highlightthickness=0)
        self.data=data
        self.foto=ImageTk.PhotoImage(desenhar('calendar',22,cor=TEXT),master=self)
        self.bind('<Configure>',self.desenhar)

    def desenhar(self,event=None):
        self.delete('all')
        w,h=self.winfo_width(),self.winfo_height()
        if w<2:return
        x1,y1,x2,y2,r=4,4,w-4,h-4,18
        self.create_polygon(x1+r,y1,x2-r,y1,x2,y1,x2,y1+r,x2,y2-r,x2,y2,
            x2-r,y2,x1+r,y2,x1,y2,x1,y2-r,x1,y1+r,x1,y1,
            smooth=True,splinesteps=24,fill=INSET,outline=EDGE)
        self.create_image(w/2,29,image=self.foto)
        self.create_text(w/2,65,text=self.data,fill=TEXT,font=('Segoe UI',14,'bold'))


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

    def roda(self,event):
        delta=-event.delta*self.passo/120
        inicio,fim=self.canvas.yview()
        if not delta or (delta<0 and inicio<=0) or (delta>0 and fim>=1):
            self.cancelar()
            return None
        atual=round(self.canvas.canvasy(0))
        if abs(event.delta)<120:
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
        self.bind('<MouseWheel>',self.rolar)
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
        aparecer(self)
        self.deiconify();barra_escura(self)
        self.grab_set()

    def rolar(self,event):
        if event.widget.winfo_class()!='TCombobox':
            self.rolagem.roda(event)
        return 'break'

    def cancelar(self):
        if self.ao_fechar: self.ao_fechar()
        self.fechar()

    def fechar(self):
        if self.exibir_job:
            self.after_cancel(self.exibir_job)
            self.exibir_job=None
        self.grab_release();self.destroy()
        if self.anterior and self.anterior.winfo_exists(): self.anterior.focus_set()


class Scrollbar(tk.Canvas):
    """Indicador discreto, arredondado, com arraste, páginas e teclado."""
    def __init__(self,parent,command,orient='vertical',roda=None):
        self.vertical=orient=='vertical'
        super().__init__(parent,bg=fundo(parent),highlightthickness=0,bd=0,takefocus=True,
                         **({'width':14} if self.vertical else {'height':14}))
        self.command=command;self.first=0.;self.last=1.;self.drag=None;self.hover=False
        self.bind('<Configure>',self.draw)
        self.bind('<Enter>',lambda e:self.realcar(True));self.bind('<Leave>',lambda e:self.realcar(False))
        self.bind('<FocusIn>',self.draw);self.bind('<FocusOut>',self.draw)
        self.bind('<Button-1>',self.press);self.bind('<B1-Motion>',self.move)
        self.bind('<ButtonRelease-1>',lambda e:self.release())
        for key,delta in [('Up',-1),('Left',-1),('Down',1),('Right',1)]:
            self.bind('<'+key+'>',lambda e,d=delta:self.step(d,'units'))
        self.bind('<Prior>',lambda e:self.step(-1,'pages'));self.bind('<Next>',lambda e:self.step(1,'pages'))
        self.bind('<Home>',lambda e:self.goto(0));self.bind('<End>',lambda e:self.goto(1))
        self.bind('<MouseWheel>',roda or (lambda e:self.step(-int(e.delta/120),'units')))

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
        color=MUTED if self.hover or self.drag or self.focus_get()==self else EDGE
        coords=(7,start+3,7,start+size-3) if self.vertical else (start+3,7,start+size-3,7)
        if not hasattr(self,'indicador'):
            self.indicador=self.create_line(*coords,fill=color,width=6,capstyle='round',tags='indicador')
        else:
            self.coords(self.indicador,*coords)
            self.itemconfigure(self.indicador,fill=color,state='normal')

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
    root.option_add('*TCombobox*Listbox.font',('Segoe UI',11))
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
                    padding=(12,14),font=('Segoe UI',10,'bold'))
    style.map('Treeview.Heading',background=[('active',HOVER)],relief=[('active','flat'),('pressed','flat')])
