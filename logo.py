"""Logo do app e a coreografia da abertura, como geometria pura.

A marca é a carteira do ícone, refinada: placa marfim, carteira grafite, o
fecho redondo e dois cartões da paleta semi-pastel saindo do bolso (Lavanda
atrás, Rosa na frente). O nome "finanças." usa a mesma Georgia itálica do
cabeçalho, com o ponto final na cor Rosa: é o fecho da carteira virando
pontuação.

Nada aqui conhece o Tk. ``Coreografia.quadro(t)`` devolve uma lista de formas
(polígonos, elipses e letras) para o instante t, em segundos. O mesmo quadro é
desenhado por dois "pincéis":

* ``abertura.py`` desenha no Canvas do Tk, reaproveitando os itens a cada
  quadro (só coords e cores mudam, nada é recriado);
* ``desenhar_pil`` desenha com Pillow, supersampled, para gerar o PNG do logo,
  os ícones e a prévia em GIF. Prévia e app usam exatamente as mesmas contas.

As curvas são as molas analíticas de ``movimento.py``: dado t, a pose é
determinística, então pular, repetir ou gravar quadro a quadro dá o mesmo
resultado.
"""
import math

from cartoes import CORES_CARTAO
from movimento import ENTRADA, PADRAO, SUAVE, misturar, mola, recuo

FUNDO = '#222222'            # o mesmo BG do app (material_ui)
MARFIM = CORES_CARTAO['Branco']
CARTEIRA = '#1d1b19'         # grafite quase preto, quente como o Preto da paleta
LINHA = '#4b4844'            # a linha rosada sob o cabeçalho
FONTE = 'Georgia'
NOME = 'finanças'
PX_POR_PONTO = 1.0           # Tk no macOS: 1 pt = 1 px. No X11/Windows, 96/72.

# Ordem de desenho, de trás para frente: Lavanda atrás, Rosa na frente.
CARTOES = ('Lavanda', 'Rosa')
POSE_FINAL = {
    'Lavanda': (-0.04, -0.165, -10.0),
    'Rosa': (0.025, -0.105, -3.5),
}

# Proporções em frações do lado da placa (1.0), com origem no centro dela.
RAIO_PLACA = 0.225
CARTEIRA_CAIXA = (0.0, 0.085, 0.72, 0.43, 0.085)   # cx, cy, largura, altura, raio
FECHO = (0.235, 0.09, 0.05)                        # cx, cy, raio
CARTAO = (0.54, 0.34, 0.045)                       # largura, altura, raio (ISO 7810)
ESCONDIDO = (0.0, 0.12, 0.0)                       # cartão inteiro atrás da carteira

# Linha do tempo (segundos). Curta e direta: ~1,4 s do primeiro quadro até o
# logo pousar no cabeçalho. Tudo já nasce no lugar; só a escala, a cor e os
# cartões se mexem antes do voo.
ENTRAR = (0.00, 0.40)        # a placa cresce com mola e acende do fundo
CARTEIRA_T = (0.06, 0.34)
FECHO_T = (0.18, 0.26)
CARTOES_T = (0.16, 0.38)     # Lavanda e Rosa sobem do bolso, um atrás do outro
NOME_T = (0.20, 0.28)
SAIDA = 0.48
FIM_CENA = 0.92              # início do voo até o cabeçalho
DURACAO = FIM_CENA + SAIDA

_ENTRAR = mola(.72, 1.15)
_POP = mola(.6, 1.3)
_CARTAO = mola(.5, 1.4)
_PONTO = mola(.45, 1.6)


def fase(t, inicio, duracao, curva=lambda x: x):
    if duracao <= 0:
        return 1.0 if t >= inicio else 0.0
    x = (t - inicio) / duracao
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    return curva(x)


def lerp(a, b, t):
    return a + (b - a) * t


# ------------------------------------------------------------- geometria
def retangulo(cx, cy, w, h, r, angulo=0.0, passos=None):
    """Retângulo arredondado como polígono (arcos explícitos, sem 'smooth').

    Pontos explícitos fazem Tk e Pillow desenharem a mesma silhueta. angulo em
    graus, sentido horário na tela (y para baixo).
    """
    w, h = max(0.0, w), max(0.0, h)
    r = max(0.0, min(r, w / 2, h / 2))
    if passos is None:
        # Arcos lisos em qualquer tamanho, sem pontos à toa nos pequenos.
        passos = max(4, min(24, round(r / 3)))
    hw, hh = w / 2, h / 2
    cantos = ((hw - r, -hh + r, -90), (hw - r, hh - r, 0), (-hw + r, hh - r, 90), (-hw + r, -hh + r, 180))
    pontos = []
    for ox, oy, inicio in cantos:
        for i in range(passos + 1):
            a = math.radians(inicio + 90 * i / passos)
            pontos.append((ox + r * math.cos(a), oy + r * math.sin(a)))
    c, s = math.cos(math.radians(angulo)), math.sin(math.radians(angulo))
    return [(cx + x * c - y * s, cy + x * s + y * c) for x, y in pontos]


class Forma:
    """Uma forma do quadro. chave é estável entre quadros (o Tk reusa o item)."""
    __slots__ = ('chave', 'tipo', 'pontos', 'cor', 'texto', 'tamanho')

    def __init__(self, chave, tipo, pontos, cor, texto='', tamanho=0):
        self.chave, self.tipo, self.pontos, self.cor = chave, tipo, pontos, cor
        self.texto, self.tamanho = texto, tamanho

    def __repr__(self):
        return f'Forma({self.chave!r}, {self.tipo!r})'


def marca(cx, cy, lado, cartoes=None, placa=1.0, carteira=1.0, fecho=1.0, squash=(1.0, 1.0)):
    """Formas do logo com a placa de lado ``lado`` centrada em (cx, cy).

    cartoes: {nome: (x, y, angulo)} em frações da placa (None = pose final).
    placa/carteira/fecho: escala de 0 a 1 de cada parte (para a coreografia).
    """
    formas = []
    lado_placa = lado * placa
    raio = min(lado_placa / 2, lerp(lado * 0.07, lado * RAIO_PLACA, min(1.0, max(0.0, (placa - 0.14) / 0.86))))
    if lado_placa > 0.5:
        sx, sy = squash
        formas.append(Forma('placa', 'poligono',
                            retangulo(cx, cy, lado_placa * sx, lado_placa * sy, raio * min(sx, sy)), MARFIM))
    poses = POSE_FINAL if cartoes is None else cartoes
    cw, ch, cr = CARTAO
    for nome in CARTOES:
        pose = poses.get(nome)
        if pose is None:
            continue
        x, y, ang = pose
        formas.append(Forma('cartao-' + nome, 'poligono',
                            retangulo(cx + x * lado, cy + y * lado, cw * lado, ch * lado, cr * lado, ang),
                            CORES_CARTAO[nome]))
    if carteira > 0.002:
        bx, by, bw, bh, br = CARTEIRA_CAIXA
        # Cresce a partir do fecho, como se a carteira se desdobrasse dele.
        ox, oy = FECHO[0], FECHO[1]
        k = carteira
        x = lerp(ox, bx, k)
        y = lerp(oy, by, k)
        formas.append(Forma('carteira', 'poligono',
                            retangulo(cx + x * lado, cy + y * lado, bw * lado * k, bh * lado * min(1.15, k * 1.05),
                                      br * lado * k), CARTEIRA))
    if fecho > 0.002:
        fx, fy, fr = FECHO
        r = fr * lado * fecho
        formas.append(Forma('fecho', 'elipse',
                            (cx + fx * lado - r, cy + fy * lado - r, cx + fx * lado + r, cy + fy * lado + r), MARFIM))
    return formas


# ---------------------------------------------------------- coreografia
class Coreografia:
    """A abertura inteira, quadro a quadro.

    largura/altura: tamanho da área. medir(texto, tamanho) -> largura em px na
    fonte do nome. destino(): {'marca': (cx, cy, lado), 'nome': (cx, cy, tamanho)}
    para onde logo e nome voam na saída (o cabeçalho), consultado uma vez.
    """

    def __init__(self, largura, altura, medir, destino=None, fundo=FUNDO, tinta=MARFIM):
        self.largura, self.altura = largura, altura
        self.medir = medir
        self.destino = destino
        self.fundo, self.tinta = fundo, tinta
        self.lado = max(120, min(250, round(min(largura, altura) * 0.27)))
        self.tamanho_nome = max(26, round(self.lado * 0.25))
        self._alvo = None

    def alvo(self):
        if self._alvo is None:
            alvo = self.destino() if self.destino else None
            self._alvo = alvo or {
                'marca': (48, 30, 30),
                'nome': (120, 30, 24),
            }
        return self._alvo

    # ---- partes do quadro
    def _cartoes(self, t):
        hx, hy, ha = ESCONDIDO
        poses = {}
        for ordem, nome in enumerate(('Lavanda', 'Rosa')):
            k = fase(t, CARTOES_T[0] + ordem * 0.06, CARTOES_T[1], _CARTAO)
            if k <= 0:
                continue
            fx, fy, fa = POSE_FINAL[nome]
            poses[nome] = (lerp(hx, fx, k), lerp(hy, fy, k), lerp(ha, fa, k))
        return poses

    def _nome(self, t, cx, cy, tamanho, cor_final, progresso_saida):
        formas = []
        letras = NOME
        largura_total = self.medir(letras + '.', tamanho)
        x0 = cx - largura_total / 2
        for i, letra in enumerate(letras):
            k = 1.0 if progresso_saida > 0 else fase(t, NOME_T[0] + i * 0.02, NOME_T[1], ENTRADA)
            if k <= 0:
                continue
            x = x0 + self.medir(letras[:i], tamanho)
            dy = (1 - k) * tamanho * 0.25
            formas.append(Forma(f'letra-{i}', 'texto', (x, cy + dy), misturar(self.fundo, cor_final, k),
                                letra, tamanho))
        inicio_ponto = NOME_T[0] + len(letras) * 0.02 + 0.04
        k = 1.0 if progresso_saida > 0 else fase(t, inicio_ponto, 0.34, _PONTO)
        if k > 0:
            x = x0 + self.medir(letras, tamanho)
            dy = -(1 - k) * tamanho * 1.2
            formas.append(Forma('ponto', 'texto', (x, cy + dy), CORES_CARTAO['Rosa'], '.', tamanho))
        return formas

    def quadro(self, t):
        cx, cy = self.largura / 2, self.altura / 2
        lado = self.lado
        # Logo e nome já nascem centralizados como conjunto.
        base_y = cy - self.tamanho_nome * 0.6
        nome_y = base_y + lado * 0.5 + self.tamanho_nome * 1.05

        saida = fase(t, FIM_CENA, SAIDA * 0.85, PADRAO)
        if saida > 0:
            alvo = self.alvo()
            mx, my, ml = alvo['marca']
            nx, ny, nt = alvo['nome']
            arco = math.sin(math.pi * saida) * lado * 0.08
            formas = marca(lerp(cx, mx, saida) - arco, lerp(base_y, my, saida), lerp(lado, ml, saida))
            k_nome = fase(t, FIM_CENA + 0.03, SAIDA * 0.85, PADRAO)
            tam = max(1, round(lerp(self.tamanho_nome, nt, k_nome)))
            formas += self._nome(t, lerp(cx, nx, k_nome), lerp(nome_y, ny, k_nome), tam, self.tinta, saida)
            return formas

        entrar = fase(t, ENTRAR[0], ENTRAR[1], _ENTRAR)
        # Começa a 55% do tamanho, então nunca há um "ponto" minúsculo.
        placa = lerp(0.55, 1.0, entrar) if t > 0 else 0.55
        carteira = fase(t, CARTEIRA_T[0], CARTEIRA_T[1], _POP)
        fecho = fase(t, FECHO_T[0], FECHO_T[1], lambda x: recuo(x, 2.0))
        formas = marca(cx, base_y, lado * placa, cartoes=self._cartoes(t),
                       placa=1.0, carteira=carteira, fecho=fecho)
        acender = fase(t, ENTRAR[0], ENTRAR[1] * 0.5, ENTRADA)
        for forma in formas:
            if forma.chave == 'placa':
                forma.cor = misturar(self.fundo, forma.cor, acender)
        formas += self._nome(t, cx, nome_y, self.tamanho_nome, self.tinta, 0)
        return formas

    def cortina(self, t):
        """Altura (0..1) da cortina que sobe revelando o app na saída."""
        return 1 - fase(t, FIM_CENA + 0.06, SAIDA - 0.06, SUAVE)


# --------------------------------------------------------------- Pillow
def _fonte_pil(tamanho):
    from PIL import ImageFont
    candidatos = (
        '/System/Library/Fonts/Supplemental/Georgia Italic.ttf',
        '/Library/Fonts/Georgia Italic.ttf',
        'C:/Windows/Fonts/georgiai.ttf',
        '/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf',
        '/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf',
    )
    for caminho in candidatos:
        try:
            return ImageFont.truetype(caminho, tamanho)
        except OSError:
            continue
    return ImageFont.load_default()


def medidor_pil(escala=1.0):
    cache = {}

    def medir(texto, tamanho):
        tamanho_px = max(1, round(tamanho * escala * PX_POR_PONTO))
        fonte = cache.get(tamanho_px)
        if fonte is None:
            fonte = cache[tamanho_px] = _fonte_pil(tamanho_px)
        return fonte.getlength(texto) / escala
    return medir


def desenhar_pil(formas, tamanho, fundo=FUNDO, escala=3, imagem=None):
    """Rasteriza formas com supersampling (escala) e devolve uma imagem RGBA.

    imagem: fundo opcional (PIL) do tamanho final, para compor sobre o app.
    """
    from PIL import Image, ImageDraw
    largura, altura = tamanho
    grande = Image.new('RGBA', (largura * escala, altura * escala), fundo if fundo else (0, 0, 0, 0))
    if imagem is not None:
        grande.paste(imagem.convert('RGBA').resize(grande.size, Image.LANCZOS))
    pincel = ImageDraw.Draw(grande)
    fontes = {}
    for forma in formas:
        if forma.tipo == 'poligono':
            pincel.polygon([(x * escala, y * escala) for x, y in forma.pontos], fill=forma.cor)
        elif forma.tipo == 'elipse':
            x0, y0, x1, y1 = forma.pontos
            pincel.ellipse((x0 * escala, y0 * escala, x1 * escala, y1 * escala), fill=forma.cor)
        elif forma.tipo == 'texto':
            tamanho_px = max(1, round(forma.tamanho * escala * PX_POR_PONTO))
            fonte = fontes.get(tamanho_px)
            if fonte is None:
                fonte = fontes[tamanho_px] = _fonte_pil(tamanho_px)
            x, y = forma.pontos
            pincel.text((x * escala, y * escala), forma.texto, font=fonte, fill=forma.cor, anchor='ls')
    return grande.resize((largura, altura), Image.LANCZOS)


def logo_png(lado=1024, margem=0.0, fundo=None):
    """O logo final como imagem (para ícones). margem em fração do lado."""
    interno = lado * (1 - 2 * margem)
    # Os cartões passam um pouco da placa: deixa folga para não cortar.
    return desenhar_pil(marca(lado / 2, lado / 2 + interno * 0.0, interno), (lado, lado), fundo=fundo, escala=2)


if __name__ == '__main__':
    # python logo.py  ->  regrava o PNG do logo a partir desta geometria.
    from pathlib import Path
    destino = Path(__file__).resolve().parent / 'financas-pessoais-v3.png'
    logo_png(1024).save(destino)
    print(destino)
