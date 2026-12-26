"""Imagens locais armazenadas no próprio banco, sem depender do arquivo original."""
from material_ui import Frame, texto
from io import BytesIO
from pathlib import Path
import warnings
from PIL import Image, ImageOps, ImageTk, UnidentifiedImageError
from tkinter import ttk, filedialog

FORMATOS = ('PNG','JPEG','WEBP','ICO','BMP','GIF')
LIMITE_BYTES = 20 * 1024 * 1024
LIMITE_PIXELS = 25_000_000


def preparar_imagem(dados):
    if dados is None:
        return None
    if not isinstance(dados, bytes) or not dados or len(dados) > LIMITE_BYTES:
        raise ValueError('Escolha uma imagem de até 20 MB.')
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(BytesIO(dados)) as original:
                if original.format not in FORMATOS:
                    raise ValueError('Formato não suportado. Use PNG, JPG, WebP, ICO, BMP ou GIF.')
                if original.width * original.height > LIMITE_PIXELS:
                    raise ValueError('A imagem deve ter no máximo 25 milhões de pixels.')
                original.seek(0)
                imagem = ImageOps.exif_transpose(original).convert('RGBA')
                imagem.thumbnail((1600,1600),Image.Resampling.LANCZOS)
                saida = BytesIO()
                imagem.save(saida,format='PNG')
                return saida.getvalue()
    except (OSError, UnidentifiedImageError, Image.DecompressionBombError, Image.DecompressionBombWarning) as erro:
        raise ValueError('Não foi possível ler essa imagem. Escolha outro arquivo.') from erro


def carregar_arquivo(caminho):
    with Path(caminho).open('rb') as arquivo:
        return preparar_imagem(arquivo.read(LIMITE_BYTES + 1))


def miniatura(dados, tamanho, master):
    with Image.open(BytesIO(dados)) as original:
        imagem = original.convert('RGBA')
        imagem.thumbnail(tamanho,Image.Resampling.LANCZOS)
        return ImageTk.PhotoImage(imagem,master=master)


class CampoImagem(Frame):
    def __init__(self, parent, dados=None, titulo='Imagem (opcional)', icone=False,compacto=False):
        super().__init__(parent,padding=(0,0 if compacto else 12))
        if titulo: texto(self,titulo,bold=True).pack(anchor='center',pady=(0,12))
        content=Frame(self);content.pack(anchor='center')
        self.dados = dados
        self.tamanho = (48,48) if compacto else (80,80) if icone else (160,120)
        self.preview = texto(content)
        self.preview.pack(side='left',padx=(0,12))
        acoes = Frame(content)
        acoes.pack(side='left')
        from material_ui import IconButton
        IconButton(acoes,'Escolher imagem',self.escolher,'image').pack(side='left',padx=4)
        IconButton(acoes,'Remover imagem',self.remover,'close').pack(side='left',padx=4)
        self.erro = texto(self,bold=True,wraplength=360,justify='left')
        self.atualizar()

    def get(self):
        return self.dados

    def delete(self, *args):
        self.remover()

    def insert(self, index, dados):
        self.dados = dados
        self.atualizar()

    def escolher(self):
        caminho = filedialog.askopenfilename(parent=self.winfo_toplevel(),title='Escolher imagem',
            filetypes=[('Imagens','*.png *.jpg *.jpeg *.webp *.ico *.bmp *.gif')])
        if not caminho:
            return
        try:
            dados = carregar_arquivo(caminho)
        except (OSError,ValueError) as erro:
            self.erro.configure(text=str(erro));self.erro.pack(anchor='w',pady=(6,0))
            return
        self.dados = dados
        self.atualizar()

    def remover(self):
        self.dados = None
        self.atualizar()

    def atualizar(self):
        self.erro.pack_forget()
        self.foto = None
        if self.dados:
            try:
                self.foto = miniatura(self.dados,self.tamanho,self)
            except (OSError,ValueError):
                self.preview.configure(image='',text='Imagem indisponível')
                return
        self.preview.configure(image=self.foto or '',text='' if self.foto else 'Sem imagem')


def imagem_na_lista(tree, identificador, dados):
    if not hasattr(tree,'fotos'):
        tree.fotos = {}
        tree.configure(show='tree headings',style='Imagens.Treeview')
        ttk.Style(tree).configure('Imagens.Treeview',rowheight=38)
        tree.heading('#0',text='Imagem')
        tree.column('#0',width=64,minwidth=64,stretch=False)
    if dados:
        try:
            tree.fotos[identificador] = miniatura(dados,(32,32),tree)
            tree.item(identificador,image=tree.fotos[identificador])
        except (OSError,ValueError):
            pass
