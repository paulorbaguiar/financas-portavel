"""Cantos lisos: retângulos arredondados, pílulas e círculos desenhados pelo Pillow.

O Canvas do Tk arredonda cada ponto de um polígono para o pixel inteiro. Numa tela
comum (não Retina) a curva vira uma escada, mesmo com a suavização do macOS. Aqui a
borda é calculada em resolução maior e reduzida, com transparência de verdade.
"""
import math
from functools import lru_cache
from weakref import WeakValueDictionary
from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageTk

ESCALA = 8
AREA_INTEIRA = 12000  # Acima disso só os cantos são imagem; o miolo são retângulos.


@lru_cache(maxsize=512)
def canto(raio):
    """Cobertura do canto superior esquerdo, de 0 a 255. O raio anda de meio em meio ponto."""
    lado = max(1, math.ceil(raio))
    grande = Image.new('L', (lado*ESCALA, lado*ESCALA))
    longe = lado*ESCALA*4
    ImageDraw.Draw(grande).rounded_rectangle((0, 0, longe, longe), raio*ESCALA, fill=255)
    return grande.reduce(ESCALA)


def quatro(raio):
    """Os cantos na ordem topo-esquerda, topo-direita, base-direita, base-esquerda."""
    a = canto(raio)
    b = a.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    return a, b, b.transpose(Image.Transpose.FLIP_TOP_BOTTOM), a.transpose(Image.Transpose.FLIP_TOP_BOTTOM)


def mascara(w, h, raio):
    raio = max(0, min(round(raio*2)/2, w/2, h/2))
    imagem = Image.new('L', (w, h), 255)
    if raio:
        n = math.ceil(raio)
        for tampa, onde in zip(quatro(raio), ((0, 0), (w-n, 0), (w-n, h-n), (0, h-n))):
            imagem.paste(tampa, onde)
    return imagem


def bitmap(w, h, raio, fill, outline='', largura=1):
    """RGBA da forma. Sem `fill`, só o contorno."""
    alpha = mascara(w, h, raio)
    if not outline or outline == fill:
        imagem = Image.new('RGB', (w, h), fill)
    else:
        largura = max(1, round(largura))
        imagem = Image.new('RGB', (w, h), outline)
        if w > 2*largura and h > 2*largura:
            dentro = Image.new('L', (w, h))
            dentro.paste(mascara(w - 2*largura, h - 2*largura, max(0, raio - largura)), (largura, largura))
            if fill:
                imagem.paste(ImageColor.getrgb(fill), (0, 0, w, h), dentro)
            else:
                alpha = ImageChops.subtract(alpha, dentro)
    imagem.putalpha(alpha)
    return imagem


def foto(canvas, chave, criar):
    """Imagens iguais são compartilhadas enquanto alguém as usa."""
    vivas = canvas._root().__dict__.setdefault('_formas_vivas', WeakValueDictionary())
    imagem = vivas.get(chave)
    if imagem is None:
        imagem = vivas[chave] = ImageTk.PhotoImage(criar(), master=canvas._root())
    return imagem


def guardar(canvas, item, imagem):
    """O Tk não segura a imagem: o canvas guarda as dos itens que ainda existem."""
    usadas = canvas.__dict__.setdefault('_formas', {})
    usadas[item] = imagem
    if len(usadas) > canvas.__dict__.get('_formas_limite', 48):
        existentes = set(canvas.find_all())
        for antigo in [i for i in usadas if i not in existentes]:
            del usadas[antigo]
        canvas._formas_limite = 2*len(usadas) + 48


def medir(x1, y1, x2, y2):
    x1, y1 = round(x1), round(y1)
    return x1, y1, max(1, round(x2) - x1), max(1, round(y2) - y1)


def inteira(canvas, w, h, raio, fill, outline, largura):
    raio = min(round(raio*2)/2, w/2, h/2)
    return foto(canvas, (w, h, raio, fill, outline, largura),
                lambda: bitmap(w, h, raio, fill, outline, largura))


def forma(canvas, x1, y1, x2, y2, raio, fill, outline='', width=1, tags=()):
    """Desenha a forma e devolve o item (o último, quando ela é montada em partes)."""
    x, y, w, h = medir(x1, y1, x2, y2)
    raio = max(0, min(raio, w/2, h/2))
    if outline or w*h <= AREA_INTEIRA:
        imagem = inteira(canvas, w, h, raio, fill, outline, width)
        item = canvas.create_image(x, y, anchor='nw', image=imagem, tags=tags)
        guardar(canvas, item, imagem)
        return item
    n = math.ceil(round(raio*2)/2)
    canvas.create_rectangle(x + n, y, x + w - n, y + h, fill=fill, outline='', width=0, tags=tags)
    canvas.create_rectangle(x, y + n, x + w, y + h - n, fill=fill, outline='', width=0, tags=tags)
    return cantos(canvas, x, y, x + w, y + h, raio, fill, tags, dentro=True)


def repintar(canvas, item, x1, y1, x2, y2, raio, fill, outline='', width=1):
    """Muda tamanho e cores de uma forma de imagem única, sem recriar o item."""
    x, y, w, h = medir(x1, y1, x2, y2)
    imagem = inteira(canvas, w, h, raio, fill, outline, width)
    canvas.coords(item, x, y)
    canvas.itemconfigure(item, image=imagem)
    guardar(canvas, item, imagem)


def cantos(canvas, x1, y1, x2, y2, raio, cor, tags=(), dentro=False):
    """Os quatro cantos: a sobra de fora, na cor do fundo, por cima de um retângulo reto.

    Assim o cartão muda de cor sem refazer imagem, e a arte dele não vaza.
    Com `dentro`, pinta a parte de dentro."""
    x, y, w, h = medir(x1, y1, x2, y2)
    raio = max(0, min(round(raio*2)/2, w/2, h/2))
    if not raio:
        return None
    n = math.ceil(raio)
    for lado, onde in enumerate(((x, y), (x+w-n, y), (x+w-n, y+h-n), (x, y+h-n))):
        def criar():
            tampa = quatro(raio)[lado]
            imagem = Image.new('RGB', tampa.size, cor)
            imagem.putalpha(tampa if dentro else ImageChops.invert(tampa))
            return imagem
        imagem = foto(canvas, ('canto', lado, raio, cor, dentro), criar)
        item = canvas.create_image(*onde, anchor='nw', image=imagem, tags=tags)
        guardar(canvas, item, imagem)
    return item


def disco(canvas, cx, cy, raio, fill='', outline='', width=1, tags=()):
    return forma(canvas, cx - raio, cy - raio, cx + raio, cy + raio, raio, fill, outline, width, tags)
