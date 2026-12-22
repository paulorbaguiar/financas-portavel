"""Cores de cartas; os nomes legados continuam válidos no banco local."""
import colorsys
from functools import lru_cache

PASTEIS = {
    'Rosa':'#f9d2df', 'Coral':'#f7c9bf', 'Pêssego':'#f9dcc5',
    'Âmbar':'#f4dfbc', 'Amarelo':'#f7edba', 'Lima':'#e9edc1',
    'Verde':'#d5e4be', 'Menta':'#cce8d6', 'Turquesa':'#c5e6df',
    'Celeste':'#cce7ee', 'Azul':'#ceddf5', 'Pervinca':'#d7d8f4',
    'Lilás':'#e3d5f2', 'Malva':'#eed1e8', 'Prata azulada':'#d9e2e9',
}
EDITORIAIS = {
    'Grafite':'#494743', 'Azul-tinta':'#274867', 'Ameixa':'#633d58',
    'Terracota':'#854a31', 'Verde-pinho':'#245747', 'Petróleo':'#285c60',
    'Ardósia':'#465668', 'Oliva':'#515b39', 'Tabaco':'#644938',
    'Bordô':'#70394a', 'Índigo':'#48456a', 'Ocre':'#785a32',
}
CORES = {'Branco':'#f0eadc', **EDITORIAIS, **PASTEIS}


def validar_cor(nome):
    if nome not in CORES:
        raise ValueError('Selecione uma cor da paleta.')
    return nome


def tons(nome):
    base = CORES.get(nome, CORES['Branco'])
    rgb = [int(base[i:i+2],16)/255 for i in (1,3,5)]
    h,l,s = colorsys.rgb_to_hls(*rgb)
    detalhe = colorsys.hls_to_rgb(h, .58, min(.70,max(.28,s*1.3)))
    return base, '#'+''.join(f'{round(v*255):02x}' for v in detalhe)


@lru_cache(maxsize=None)
def viva(nome):
    """A cor da compra em todo lugar, da bolha à página inteira: mesmo matiz, sempre visível no fundo escuro.

    Os pastéis ganham corpo e os tons escuros clareiam até se destacarem do fundo."""
    base = CORES.get(nome, CORES['Branco'])
    if nome not in EDITORIAIS and nome not in PASTEIS:
        return base
    h,l,s = colorsys.rgb_to_hls(*(int(base[i:i+2],16)/255 for i in (1,3,5)))
    if nome in PASTEIS:
        l,s = l-.09, min(.82,max(.42,s))
    else:
        l,s = max(.60,l+.18), s if s<.08 else max(.34,s*.92)
    return '#'+''.join(f'{round(v*255):02x}' for v in colorsys.hls_to_rgb(h,l,s))


def sugerir(usadas):
    """Cor para um cadastro novo: a menos usada e, entre as empatadas, a mais distante das que já existem."""
    usadas = list(usadas)
    vistas = {'Branco', 'Grafite', *usadas} & set(CORES)
    rgb = {nome: [int(viva(nome)[i:i+2],16) for i in (1,3,5)] for nome in CORES}
    def distancia(nome):
        return min(sum((a-b)**2 for a,b in zip(rgb[nome],rgb[u])) for u in vistas)
    candidatas = [nome for nome in CORES if nome != 'Branco']
    return min(candidatas, key=lambda nome: (usadas.count(nome), -distancia(nome)))


def luminancia(cor):
    valores = [int(cor[i:i+2],16)/255 for i in (1,3,5)]
    return sum((v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4)*peso
               for v,peso in zip(valores,(.2126,.7152,.0722)))


def contraste(a, b):
    menor,maior = sorted((luminancia(a),luminancia(b)))
    return (maior+.05)/(menor+.05)


def tinta(cor):
    lum = luminancia(cor)
    if (lum+.05)/.06 >= 4.5:
        return '#191916'
    return '#ffffff' if 1.05/(lum+.05) >= 4.5 else '#000000'


class CampoCor:
    """Constrói o controle apenas quando a UI pede; mantém importação do modelo leve."""
    def __new__(cls,parent,nome='Branco'):
        import tkinter as tk
        from material_ui import Frame, fundo, texto, TEXT, MUTED
        class Controle(Frame):
            """Paleta clicável: a cor é escolhida vendo a cor. As setas do teclado percorrem a paleta."""
            PASSO=34
            def __init__(self):
                super().__init__(parent)
                self.valor=tk.StringVar(self,value=nome)
                self.nomes=list(CORES)
                self.sobre=None
                self.colunas=14
                self.paleta=tk.Canvas(self,width=1,height=2*self.PASSO,bg=fundo(self),highlightthickness=0,bd=0,
                    takefocus=True,cursor='hand2')
                self.paleta.pack(fill='x')
                self.rotulo=texto(self,muted=True)
                self.rotulo.pack(anchor='w',padx=4,pady=(4,0))
                p=self.paleta
                p.bind('<Configure>',self.dimensionar)
                p.bind('<FocusIn>',lambda e:self.desenhar());p.bind('<FocusOut>',lambda e:self.desenhar())
                p.bind('<Motion>',lambda e:self.apontar(self.em(e.x,e.y)))
                p.bind('<Leave>',lambda e:self.apontar(None))
                p.bind('<Button-1>',self.clicar)
                for tecla,delta in (('Left',-1),('Right',1),('Up',None),('Down',None)):
                    p.bind(f'<{tecla}>',lambda e,t=tecla,d=delta:self.andar(d or (-self.colunas if t=='Up' else self.colunas)))
                self.valor.trace_add('write',lambda *args:self.desenhar())
                self.desenhar()
            def dimensionar(self,event):
                self.colunas=max(1,min(14,event.width//self.PASSO))
                altura=-(-len(self.nomes)//self.colunas)*self.PASSO
                if int(self.paleta['height'])!=altura: self.paleta.configure(height=altura)
                self.desenhar()
            def em(self,x,y):
                coluna,linha=int(x//self.PASSO),int(y//self.PASSO)
                n=linha*self.colunas+coluna
                return n if 0<=coluna<self.colunas and 0<=n<len(self.nomes) else None
            def apontar(self,n):
                if n!=self.sobre:
                    self.sobre=n;self.desenhar()
            def clicar(self,event):
                self.paleta.focus_set()
                n=self.em(event.x,event.y)
                if n is not None: self.set(self.nomes[n])
            def andar(self,delta):
                n=self.nomes.index(self.get())+delta
                if 0<=n<len(self.nomes): self.set(self.nomes[n])
                return 'break'
            def desenhar(self):
                p=self.paleta;p.delete('all')
                atual=self.get()
                foco=p.focus_get()==p
                for n,cor in enumerate(self.nomes):
                    cx=(n%self.colunas+.5)*self.PASSO;cy=(n//self.colunas+.5)*self.PASSO
                    if cor==atual:
                        p.create_oval(cx-15,cy-15,cx+15,cy+15,outline=TEXT if foco else MUTED,width=2)
                    r=10 if cor==atual else 13 if n==self.sobre else 12
                    p.create_oval(cx-r,cy-r,cx+r,cy+r,fill=viva(cor),outline='')
                self.rotulo.configure(text=self.nomes[self.sobre] if self.sobre is not None else atual)
            def ao_mudar(self,acao):
                """acao(cor viva) agora e a cada troca."""
                self.valor.trace_add('write',lambda *args:acao(viva(self.get())))
                acao(viva(self.get()))
            def get(self):return self.valor.get()
            def set(self,nome):self.valor.set(validar_cor(nome))
        return Controle()


def campo_cor(parent,nome='Branco'):
    controle=CampoCor(parent,nome)
    controle.pack(fill='x',pady=12)
    return controle
