"""Componentes locais do tema Night Mode Purple, sem dependências extras."""
import fonte
import tkinter as tk
from tkinter import ttk

BG = '#0d0b11'
SURFACE = '#15121b'
SURFACE2 = '#211b2b'
PRIMARY = '#bda2f3'
PINK = '#a891ca'
TEXT = '#f2eef7'
MUTED = '#b3aabd'
INK = '#1b112b'
BORDER = '#393044'


def tema(root):
    root.configure(bg=BG)
    fonte.escolher(root)
    root.option_add('*Font', (fonte.FAMILIA, 11))
    style = ttk.Style(root)
    style.theme_use('clam')
    style.configure('Treeview', background=SURFACE, fieldbackground=SURFACE,
                    foreground=TEXT, rowheight=44, borderwidth=0, relief='flat', lightcolor=SURFACE, darkcolor=SURFACE, bordercolor=SURFACE, font=(fonte.FAMILIA, 11))
    style.configure('Treeview.Heading', background=SURFACE2, foreground=MUTED,
                    font=(fonte.FAMILIA, 10, 'bold'), relief='flat', padding=10)
    style.map('Treeview', background=[('selected', '#403052')], foreground=[('selected', TEXT)])
    style.map('Treeview.Heading', background=[('active', BORDER)])
    style.configure('Vertical.TScrollbar', background=BORDER, troughcolor=BG, borderwidth=0, arrowsize=12)
    style.configure('Horizontal.TScrollbar', background=BORDER, troughcolor=BG, borderwidth=0)


def label(parent, text='', size=11, bold=False, color=TEXT, bg=None, **kwargs):
    return tk.Label(parent, text=text, font=(fonte.FAMILIA, size, 'bold' if bold else 'normal'),
                    fg=color, bg=bg or parent.cget('bg'), anchor='w', **kwargs)


def roundrect(canvas, x, y, w, h, radius, **kwargs):
    r = min(radius, w/2, h/2)
    return canvas.create_polygon(x+r,y, x+w-r,y, x+w,y, x+w,y+r, x+w,y+h-r,
        x+w,y+h, x+w-r,y+h, x+r,y+h, x,y+h, x,y+h-r, x,y+r, x,y,
        smooth=True, splinesteps=24, **kwargs)


class Panel(tk.Canvas):
    def __init__(self, parent, color=SURFACE, padding=22, **kwargs):
        super().__init__(parent, bg=parent.cget('bg'), highlightthickness=0, bd=0, **kwargs)
        self.color, self.padding = color, padding
        self.body = tk.Frame(self, bg=color)
        self.window = self.create_window(padding, padding, window=self.body, anchor='nw')
        self.bind('<Configure>', self.layout)
        self.body.bind('<Configure>', self.fit)

    def fit(self, event=None):
        wanted = self.body.winfo_reqheight() + 2*self.padding
        if self.winfo_pixels(self.cget('height')) != wanted:
            self.configure(height=wanted)

    def layout(self, event=None):
        self.delete('shape')
        roundrect(self, 0, 0, self.winfo_width(), self.winfo_height(), 28,
                  fill=self.color, outline='', tags='shape')
        self.tag_lower('shape')
        self.itemconfigure(self.window, width=max(1, self.winfo_width()-2*self.padding))


class Button(tk.Canvas):
    def __init__(self, parent, text, command, primary=False, width=185):
        super().__init__(parent, width=width, height=44, bg=parent.cget('bg'),
                         highlightthickness=0, takefocus=True, cursor='hand2')
        self.text, self.command = text, command
        self.fill, self.ink = (PRIMARY, INK) if primary else (SURFACE2, TEXT)
        self.bind('<Configure>', self.draw)
        self.bind('<FocusIn>', self.draw)
        self.bind('<FocusOut>', self.draw)
        self.bind('<Button-1>', self.invoke)
        self.bind('<Return>', self.invoke)
        self.bind('<space>', self.invoke)

    def draw(self, event=None):
        self.delete('all')
        roundrect(self, 2, 2, self.winfo_width()-4, 40, 22, fill=self.fill,
                  outline=TEXT if self.focus_get() == self else self.fill, width=2)
        self.create_text(self.winfo_width()/2, 22, text=self.text, fill=self.ink,
                         font=(fonte.FAMILIA, 11, 'bold'))

    def invoke(self, event=None):
        self.focus_set()
        self.command()
        return 'break'


def field(parent, title, value='', row=0, column=0, width=22):
    frame = tk.Frame(parent, bg=parent.cget('bg'))
    frame.grid(row=row, column=column, sticky='ew', padx=(0, 16), pady=7)
    parent.columnconfigure(column, weight=1)
    label(frame, title, size=10, color=MUTED).pack(anchor='w', pady=(0, 7))
    entry = tk.Entry(frame, bg=SURFACE2, fg=TEXT, insertbackground=PRIMARY,
                     selectbackground=BORDER, selectforeground=TEXT, relief='flat',
                     highlightthickness=1, highlightbackground=BORDER, highlightcolor=PRIMARY,
                     width=width, readonlybackground=SURFACE2, disabledforeground=MUTED)
    entry.pack(fill='x', ipady=9)
    entry.insert(0, value)
    return entry


def table(parent, columns, height=6):
    frame = tk.Frame(parent, bg=parent.cget('bg'))
    frame.pack(fill='both', expand=True, pady=(10, 0))
    tree = ttk.Treeview(frame, columns=[c[0] for c in columns], show='headings',
                        selectmode='browse', height=height)
    for key, title, width in columns:
        tree.heading(key, text=title)
        tree.column(key, width=width, minwidth=60)
    vs = Scrollbar(frame, command=tree.yview)
    hs = Scrollbar(frame, orient='horizontal', command=tree.xview)
    tree.configure(yscrollcommand=vs.set, xscrollcommand=hs.set)
    tree.grid(row=0, column=0, sticky='nsew')
    vs.grid(row=0, column=1, sticky='ns')
    hs.grid(row=1, column=0, sticky='ew')
    frame.columnconfigure(0, weight=1)
    frame.rowconfigure(0, weight=1)
    return tree


class Scrollbar(tk.Canvas):
    """Dark rounded thumb with dragging, track clicks and keyboard support."""
    def __init__(self, parent, command, orient='vertical'):
        self.vertical = orient == 'vertical'
        super().__init__(parent, bg=parent.cget('bg'), highlightthickness=0,
                         bd=0, takefocus=True, **({'width':14} if self.vertical else {'height':14}))
        self.command = command
        self.first, self.last = 0.0, 1.0
        self.hover = False
        self.drag = None
        self.bind('<Configure>', self.draw)
        self.bind('<Enter>', lambda e: self.highlight(True))
        self.bind('<Leave>', lambda e: self.highlight(False))
        self.bind('<FocusIn>', self.draw)
        self.bind('<FocusOut>', self.draw)
        self.bind('<Button-1>', self.press)
        self.bind('<B1-Motion>', self.move)
        self.bind('<ButtonRelease-1>', self.release)
        self.bind('<MouseWheel>', self.wheel)
        for key, amount in (('Up',-1),('Left',-1),('Down',1),('Right',1)):
            self.bind('<'+key+'>',lambda e,a=amount:self.step(a,'units'))
        self.bind('<Prior>',lambda e:self.step(-1,'pages'))
        self.bind('<Next>',lambda e:self.step(1,'pages'))
        self.bind('<Home>',lambda e:self.goto(0))
        self.bind('<End>',lambda e:self.goto(1))

    def set(self, first, last):
        self.first=max(0.0,min(1.0,float(first)))
        self.last=max(self.first,min(1.0,float(last)))
        self.draw()

    def geometry_thumb(self):
        length=max(1,(self.winfo_height() if self.vertical else self.winfo_width())-4)
        span=self.last-self.first
        size=min(length,max(28,length*span))
        travel=length-size
        start=2+(self.first/(1-span)*travel if span<1 else 0)
        return start,size,travel,span

    def draw(self,event=None):
        self.delete('all')
        if self.last-self.first>=.999999: return
        start,size,_,_=self.geometry_thumb()
        color=PRIMARY if self.hover or self.drag is not None or self.focus_get()==self else '#62516f'
        if self.vertical:
            roundrect(self,4,start,6,size,3,fill=color,outline='')
        else:
            roundrect(self,start,4,size,6,3,fill=color,outline='')

    def highlight(self,value):
        self.hover=value; self.draw()

    def press(self,event):
        self.focus_set()
        if self.last-self.first>=.999999:return 'break'
        pos=event.y if self.vertical else event.x
        start,size,_,_=self.geometry_thumb()
        if start<=pos<=start+size: self.drag=(pos,self.first)
        else: self.command('scroll',-1 if pos<start else 1,'pages')
        self.draw()
        return 'break'

    def move(self,event):
        if self.drag is not None:
            _,_,travel,span=self.geometry_thumb()
            pos=event.y if self.vertical else event.x
            if travel>0:self.command('moveto',max(0,min(1-span,self.drag[1]+(pos-self.drag[0])*(1-span)/travel)))
        return 'break'

    def release(self,event):
        self.drag=None; self.draw()
        return 'break'

    def step(self,amount,unit):
        if self.last-self.first<.999999:self.command('scroll',amount,unit)
        return 'break'

    def goto(self,value):
        self.command('moveto',value)
        return 'break'

    def wheel(self,event):
        return self.step(-1 if event.delta>0 else 1,'units')
