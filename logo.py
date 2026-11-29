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
from movimento import ENTRADA, MOLA_FIRME, PADRAO, SUAVE, misturar, mola, recuo

FUNDO = '#222222'            # o mesmo BG do app (material_ui)
MARFIM = CORES_CARTAO['Branco']
CARTEIRA = '#1d1b19'         # grafite quase preto, quente como o Preto da paleta
LINHA = '#4b4844'            # a linha rosada sob o cabeçalho
FONTE = 'Georgia'
NOME = 'finanças'
PX_POR_PONTO = 1.0           # Tk no macOS: 1 pt = 1 px. No X11/Windows, 96/72.

# Ordem de desenho, de trás para frente. No leque os de fora ficam atrás; no
# fim só Lavanda e Rosa continuam à vista, como no ícone.
CARTOES = (
    ('Céu', -40), ('Menta', 40), ('Pêssego', -20), ('Lavanda', 20), ('Rosa', 0),
)
POSE_FINAL = {
    'Lavanda': (-0.04, -0.165, -10.0),
    'Rosa': (0.025, -0.105, -3.5),
}

# Proporções em frações do lado da placa (1.0), com origem no centro dela.
RAIO_PLACA = 0.225
CARTEIRA_CAIXA = (0.0, 0.085, 0.72, 0.43, 0.085)   # cx, cy, largura, altura, raio
FECHO = (0.235, 0.09, 0.05)                        # cx, cy, raio
CARTAO = (0.54, 0.34, 0.045)                       # largura, altura, raio (ISO 7810)
PIVO = (0.0, 0.30)                                 # base do bolso: o leque gira daqui
ESCONDIDO = (0.0, 0.12, 0.0)                       # cartão inteiro atrás da carteira

# Linha do tempo (segundos).
QUEDA = (0.00, 0.62)
INFLAR = (0.48, 0.62)
CARTEIRA_T = (0.86, 0.62)
FECHO_T = (1.18, 0.38)
LEQUE = (1.22, 0.72)
RECOLHER = (1.98, 0.64)
NOME_T = (2.18, 0.42)
PERMANENCIA = 0.42
SAIDA = 0.72
FIM_CENA = 3.30              # início da saída
DURACAO = FIM_CENA + SAIDA

_QUEDA = mola(.42, 1.5)
_INFLAR = mola(.5, 1.25)
_POP = mola(.55, 1.4)
_LEQUE = mola(.48, 1.45)
_RECOLHER = mola(.62, 1.15)
_PONTO = mola(.38, 1.7)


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
    for nome, _ in CARTOES:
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
        poses = {}
        hx, hy, ha = ESCONDIDO
        px, py = PIVO
        for ordem, (nome, angulo) in enumerate(CARTOES):
            # Do centro para fora: Rosa primeiro, os de fora por último.
            atraso = abs(angulo) / 20 * 0.055
            k1 = fase(t, LEQUE[0] + atraso, LEQUE[1], _LEQUE)
            if k1 <= 0:
                continue
            a = math.radians(angulo)
            distancia = 0.80 - abs(angulo) / 40 * 0.08
            fx, fy, fa = px + distancia * math.sin(a), py - distancia * math.cos(a), angulo
            fim = POSE_FINAL.get(nome, ESCONDIDO)
            k2 = fase(t, RECOLHER[0] + (4 - ordem) * 0.035, RECOLHER[1], _RECOLHER)
            if k2 >= 1 and nome not in POSE_FINAL:
                continue  # guardado de vez atrás da carteira
            poses[nome] = (
                hx + (fx - hx) * k1 + (fim[0] - fx) * k2,
                hy + (fy - hy) * k1 + (fim[1] - fy) * k2,
                ha + (fa - ha) * k1 + (fim[2] - fa) * k2,
            )
        return poses

    def _queda(self, t):
        """Posição vertical do ponto (fração do lado) e o achatamento do impacto."""
        k = fase(t, QUEDA[0], QUEDA[1], _QUEDA)
        y = -1.9 * (1 - k)
        e = 0.004
        v = (fase(t + e, QUEDA[0], QUEDA[1], _QUEDA) - fase(t - e, QUEDA[0], QUEDA[1], _QUEDA)) / (2 * e)
        # Rápido para baixo estica; ao quicar (v < 0) achata.
        esticar = max(-0.28, min(0.34, v * 0.085))
        sy = 1 + esticar
        return y, (1 / sy, sy)

    def _nome(self, t, cx, cy, tamanho, cor_final, progresso_saida):
        formas = []
        letras = NOME
        largura_total = self.medir(letras + '.', tamanho)
        x0 = cx - largura_total / 2
        for i, letra in enumerate(letras):
            k = 1.0 if progresso_saida > 0 else fase(t, NOME_T[0] + i * 0.048, NOME_T[1], ENTRADA)
            if k <= 0:
                continue
            x = x0 + self.medir(letras[:i], tamanho)
            dy = (1 - k) * tamanho * 0.35
            cor = misturar(self.fundo, cor_final, k)
            formas.append(Forma(f'letra-{i}', 'texto', (x, cy + dy), cor, letra, tamanho))
        inicio_ponto = NOME_T[0] + len(letras) * 0.048 + 0.05
        k = 1.0 if progresso_saida > 0 else fase(t, inicio_ponto, 0.55, _PONTO)
        if k > 0:
            x = x0 + self.medir(letras, tamanho)
            dy = -(1 - k) * tamanho * 2.6
            formas.append(Forma('ponto', 'texto', (x, cy + dy), CORES_CARTAO['Rosa'], '.', tamanho))
        return formas

    def quadro(self, t):
        cx, cy = self.largura / 2, self.altura / 2
        lado = self.lado
        # O grupo sobe para abrir espaço ao nome.
        subida = fase(t, NOME_T[0] - 0.12, 0.6, MOLA_FIRME) * lado * 0.26
        base_y = cy - subida + lado * 0.06
        nome_y = base_y + lado * 0.5 + self.tamanho_nome * 1.05

        saida = fase(t, FIM_CENA, SAIDA * 0.82, PADRAO)
        if saida > 0:
            alvo = self.alvo()
            mx, my, ml = alvo['marca']
            nx, ny, nt = alvo['nome']
            # O logo descreve um arco leve até o cabeçalho, não uma reta.
            arco = math.sin(math.pi * saida) * lado * 0.12
            cx_m = lerp(cx, mx, saida) - arco
            cy_m = lerp(base_y, my, saida)
            lado_m = lerp(lado, ml, saida)
            k_nome = fase(t, FIM_CENA + 0.05, SAIDA * 0.8, PADRAO)
            ncx = lerp(cx, nx, k_nome)
            ncy = lerp(nome_y, ny, k_nome)
            tam = max(1, round(lerp(self.tamanho_nome, nt, k_nome)))
            formas = marca(cx_m, cy_m, lado_m)
            formas += self._nome(t, ncx, ncy, tam, self.tinta, saida)
            return formas

        # Antes da carteira existir, a placa é só o ponto que cai e infla.
        y_queda, squash = self._queda(t)
        inflar = fase(t, INFLAR[0], INFLAR[1], _INFLAR)
        ponto = 0.14
        placa = lerp(ponto, 1.0, inflar)
        if inflar > 0:
            # Achatamento some enquanto infla.
            squash = (lerp(squash[0], 1, min(1, inflar * 2)), lerp(squash[1], 1, min(1, inflar * 2)))
        carteira = fase(t, CARTEIRA_T[0], CARTEIRA_T[1], _POP)
        fecho = fase(t, FECHO_T[0], FECHO_T[1], lambda x: recuo(x, 2.4))
        formas = marca(cx, base_y + y_queda * lado, lado, cartoes=self._cartoes(t),
                       placa=placa, carteira=carteira, fecho=fecho, squash=squash)
        formas += self._nome(t, cx, nome_y, self.tamanho_nome, self.tinta, 0)
        return formas

    def cortina(self, t):
        """Altura (0..1) da cortina que sobe revelando o app na saída."""
        return 1 - fase(t, FIM_CENA + 0.12, SAIDA - 0.12, SUAVE)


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
