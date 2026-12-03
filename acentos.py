"""Cores de cartas; os nomes legados continuam válidos no banco local."""
import fonte
import colorsys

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


def tinta(cor):
    valores = [int(cor[i:i+2],16)/255 for i in (1,3,5)]
    lum = sum((v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4)*peso
              for v,peso in zip(valores,(.2126,.7152,.0722)))
    if (lum+.05)/.06 >= 4.5:
        return '#191916'
    return '#ffffff' if 1.05/(lum+.05) >= 4.5 else '#000000'


class CampoCor:
    """Constrói o controle apenas quando a UI pede; mantém importação do modelo leve."""
    def __new__(cls,parent,nome='Branco'):
        import tkinter as tk
        from material_ui import Frame, Combobox, fundo
        class Controle(Frame):
            def __init__(self):
                super().__init__(parent)
                self.valor=tk.StringVar(self,value=nome)
                self.combo=Combobox(self,values=list(CORES),state='readonly',
                    textvariable=self.valor,width=18,style='Pill.TCombobox')
                self.combo.pack(side='left',fill='x',expand=True)
                self.amostra=tk.Canvas(self,width=78,height=42,bg=fundo(self),highlightthickness=0)
                self.amostra.pack(side='left',padx=(12,0))
                self.valor.trace_add('write',lambda *args:self.desenhar())
                self.desenhar()
            def desenhar(self):
                base,detalhe=tons(self.get())
                self.amostra.delete('all')
                from PIL import Image, ImageDraw, ImageTk
                imagem=Image.new('RGB',(234,126),fundo(self))
                ImageDraw.Draw(imagem).rounded_rectangle((3,3,230,122),radius=33,fill=base,outline=detalhe,width=4)
                self.amostra.foto=ImageTk.PhotoImage(imagem.resize((78,42),Image.Resampling.LANCZOS),master=self.amostra)
                self.amostra.create_image(0,0,anchor='nw',image=self.amostra.foto)
                self.amostra.create_text(28,21,text='Aa',fill=tinta(base),font=(fonte.FAMILIA,13,'bold'))
                self.amostra.create_oval(50,11,68,30,fill=detalhe,outline='')
            def get(self):return self.valor.get()
            def set(self,nome):self.valor.set(validar_cor(nome))
        return Controle()


def campo_cor(parent,nome='Branco'):
    controle=CampoCor(parent,nome)
    controle.pack(fill='x',pady=12)
    return controle
