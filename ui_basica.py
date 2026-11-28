"""Campos e tabelas nativos com a aparência material compartilhada."""
from material_ui import Frame, texto, Combobox, SURFACE
from tkinter import ttk
from datetime import date
from calendar import monthrange


def label(parent, text='', bold=False, **kwargs):
    return texto(parent, text=text, bold=bold, **kwargs)


from material_ui import Button, Scrollbar


def field(parent, title, value='', row=0, column=0, width=22):
    frame = Frame(parent)
    frame.grid(row=row, column=column, sticky='new', padx=(0, 12), pady=8)
    parent.columnconfigure(column, weight=1, uniform='fields')
    texto(frame, text=title).pack(anchor='center')
    entry = ttk.Entry(frame, width=width,justify='center')
    entry.pack(fill='x', pady=(6, 0))
    entry.insert(0, value)
    return entry


def table(parent, columns, height=6):
    frame = Frame(parent)
    frame.pack(fill='both', expand=True, pady=(6, 0))
    tree = ttk.Treeview(frame, columns=[c[0] for c in columns], show='headings',
                        selectmode='browse', height=height)
    tree.tag_configure('alternada',background=SURFACE)
    inserir=tree.insert
    def inserir_linha(parent,index,**kwargs):
        if len(tree.get_children(parent))%2:
            kwargs['tags']=(*kwargs.get('tags',()),'alternada')
        return inserir(parent,index,**kwargs)
    tree.insert=inserir_linha
    for key, title, width in columns:
        tree.heading(key, text=title, anchor='center')
        tree.column(key, width=width, minwidth=60,anchor='center')
    vs = Scrollbar(frame, orient='vertical', command=tree.yview)
    hs = Scrollbar(frame, orient='horizontal', command=tree.xview)
    tree.configure(yscrollcommand=vs.set, xscrollcommand=hs.set)
    tree.grid(row=0, column=0, sticky='nsew')
    vs.grid(row=0, column=1, sticky='ns')
    hs.grid(row=1, column=0, sticky='ew')
    frame.columnconfigure(0, weight=1)
    frame.rowconfigure(0, weight=1)
    return tree


class SeletorData(Frame):
    """Seletores nativos; mantém get/delete/insert usados pelos formulários."""
    def __init__(self, parent, value='', somente_mes=False,estilo=None):
        super().__init__(parent)
        self.somente_mes = somente_mes
        self.dia = None
        specs=[('dia','Dia',3,[]),('mes','Mês',3,[f'{m:02}' for m in range(1,13)]),
               ('ano','Ano',5,[str(y) for y in range(1900,date.today().year+101)])]
        for indice,(chave,titulo,largura,valores) in enumerate(specs):
            if chave=='dia' and somente_mes:
                continue
            # Cada seletor pertence à sua coluna: nenhum frame encobre o campo.
            coluna=Frame(self)
            self.columnconfigure(indice,weight=1,uniform='date')
            coluna.grid(row=0,column=indice,sticky='ew',padx=(0,6))
            widget=Combobox(coluna,state='readonly',width=largura,values=valores,justify='center')
            if estilo: widget.configure(style=estilo)
            widget.pack(fill='x')
            texto(coluna,text=titulo,size=9,muted=True).pack(anchor='center',padx=3,pady=(4,0))
            setattr(self,chave,widget)
        self.mes.bind('<<ComboboxSelected>>',self.ajustar)
        self.ano.bind('<<ComboboxSelected>>',self.ajustar)
        self.insert(0,value)

    def ajustar(self, event=None):
        if self.dia is not None:
            limite = monthrange(int(self.ano.get()),int(self.mes.get()))[1] if self.ano.get() and self.mes.get() else 31
            self.dia.configure(values=[f'{d:02}' for d in range(1,limite+1)])
            if self.dia.get() and int(self.dia.get()) > limite:
                self.dia.set(f'{limite:02}')

    def get(self):
        widgets = [self.mes,self.ano] if self.somente_mes else [self.dia,self.mes,self.ano]
        return '/'.join(w.get() for w in widgets) if all(w.get() for w in widgets) else ''

    def delete(self, *args):
        for w in (self.dia,self.mes,self.ano):
            if w is not None: w.set('')

    def insert(self, index, value):
        if not value:
            self.ajustar()
            return
        partes = value.split('/')
        widgets = [self.mes,self.ano] if self.somente_mes else [self.dia,self.mes,self.ano]
        for w,v in zip(widgets,partes): w.set(v)
        if self.ano.get() and self.ano.get() not in self.ano.cget('values'):
            self.ano.configure(values=sorted((*self.ano.cget('values'),self.ano.get())))
        self.ajustar()


def date_field(parent, title, value='', row=0, column=0, somente_mes=False):
    frame = Frame(parent)
    frame.grid(row=row,column=column,sticky='new',padx=(0,12),pady=8)
    parent.columnconfigure(column,weight=1,uniform='fields')
    texto(frame,text=title).pack(anchor='center')
    entry = SeletorData(frame,value,somente_mes)
    entry.pack(fill='x',pady=(6,0))
    return entry


def choice_field(parent, title, values, value='', row=0, column=0):
    frame = Frame(parent)
    frame.grid(row=row,column=column,sticky='new',padx=(0,12),pady=8)
    parent.columnconfigure(column,weight=1,uniform='fields')
    texto(frame,text=title).pack(anchor='center')
    entry = Combobox(frame,values=values,state='readonly',justify='center')
    entry.set(value)
    entry.pack(fill='x',pady=(6,0))
    return entry
