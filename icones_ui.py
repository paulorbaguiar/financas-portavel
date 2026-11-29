"""Ícones lineares locais: a mesma geometria funciona em botões e navegação."""
from functools import lru_cache
from PIL import Image, ImageDraw


@lru_cache(maxsize=96)
def desenhar(nome, tamanho=20, cor='#191916'):
    # Desenhar em resolução maior suaviza as diagonais ao reduzir o ícone.
    escala = 4
    imagem = Image.new('RGBA', (tamanho * escala, tamanho * escala))
    desenho = ImageDraw.Draw(imagem)
    fator = tamanho * escala / 24
    def linha(pontos):
        desenho.line([(x * fator, y * fator) for x, y in pontos],
                     fill=cor, width=max(1, round(1.65 * fator)), joint='curve')
    def caixa(limites, raio=3):
        desenho.rounded_rectangle(tuple(v * fator for v in limites), radius=raio * fator,
                                  outline=cor, width=max(1, round(1.65 * fator)))
    if nome == 'wallet':
        caixa((3, 6, 21, 20)); linha([(4, 7), (4, 4), (17, 4)])
        caixa((14, 11, 22, 16), 1)
    elif nome == 'repeat':
        linha([(4, 10), (4, 6), (19, 6), (16, 3)])
        linha([(19, 6), (16, 9)])
        linha([(20, 14), (20, 18), (5, 18), (8, 21)])
        linha([(5, 18), (8, 15)])
    elif nome == 'calendar':
        caixa((3, 5, 21, 21)); linha([(3, 10), (21, 10)])
        linha([(8, 3), (8, 7)]); linha([(16, 3), (16, 7)])
        linha([(8, 15), (10, 15)]); linha([(14, 15), (16, 15)])
    elif nome == 'plus':
        linha([(5, 12), (19, 12)]); linha([(12, 5), (12, 19)])
    elif nome in ('eye','eye-closed'):
        if nome=='eye':
            linha([(2,12),(5,8),(9,6),(15,6),(19,8),(22,12),(19,16),(15,18),(9,18),(5,16),(2,12)])
            caixa((9,9,15,15),3)
        else:
            linha([(3,9),(6,13),(10,15),(14,15),(18,13),(21,9)])
            for pontos in ([(5,12),(3,15)],[(9,15),(8,19)],[(15,15),(16,19)],[(19,12),(21,15)]):linha(pontos)
    elif nome in ('back', 'next'):
        sinal = 1 if nome == 'back' else -1
        linha([(12 + 4 * sinal, 5), (12 - 3 * sinal, 12), (12 + 4 * sinal, 19)])
    elif nome == 'edit':
        linha([(5, 16), (16, 5), (20, 9), (9, 20), (4, 21), (5, 16)])
        linha([(13, 8), (17, 12)])
    elif nome == 'more':
        for x in (5,12,19):
            desenho.ellipse(((x-1.5)*fator,10.5*fator,(x+1.5)*fator,13.5*fator),fill=cor)
    elif nome == 'check':
        linha([(4, 12), (10, 18), (21, 6)])
    elif nome == 'close':
        linha([(6, 6), (18, 18)]); linha([(18, 6), (6, 18)])
    elif nome == 'undo':
        linha([(4, 5), (4, 11), (10, 11)])
        linha([(4, 11), (9, 6), (16, 6), (20, 10), (20, 16), (16, 20), (10, 20)])
    elif nome == 'image':
        caixa((3, 3, 21, 21)); linha([(4, 18), (10, 12), (14, 16), (17, 13), (21, 17)])
        caixa((14, 7, 17, 10), 1.5)
    elif nome == 'card':
        caixa((2, 5, 22, 19), 3); linha([(2, 10), (22, 10)])
        linha([(6, 15), (10, 15)])
    elif nome == 'list':
        for y in (6, 12, 18):
            linha([(9, y), (21, y)])
            desenho.ellipse(((3.5)*fator, (y-1.5)*fator, 6.5*fator, (y+1.5)*fator), fill=cor)
    elif nome == 'receipt':
        linha([(5, 3), (19, 3), (19, 21), (15, 18), (12, 21), (9, 18), (5, 21), (5, 3)])
        linha([(8, 8), (16, 8)]); linha([(8, 12), (14, 12)])
    else:
        caixa((3, 3, 21, 21), 9)
        linha([(12, 10), (12, 17)]); linha([(12, 6), (12, 7)])
    return imagem.resize((tamanho, tamanho), Image.Resampling.LANCZOS)


def icone_da_acao(texto):
    """Centraliza nomes para que uma ação mantenha o mesmo símbolo em cada tela."""
    texto = texto.casefold()
    for termos, icone in (
        (('nova ', 'cadastrar'), 'plus'),
        (('salvar', 'confirmar', 'registrar', 'entendi'), 'check'),
        (('voltar', '‹'), 'back'), (('›',), 'next'),
        (('editar',), 'edit'), (('vencimento', 'mês atual'), 'calendar'),
        (('desfazer', 'reembolso', 'reativar'), 'undo'),
        (('cancelar', 'fechar', 'remover', 'limpar'), 'close'),
        (('imagem',), 'image'), (('ver parcela',), 'receipt'),
        (('assinatura',), 'repeat'), (('compra',), 'wallet'),
    ):
        if any(termo in texto for termo in termos):
            return icone
    return 'info'
