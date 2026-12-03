"""Ícones de interface do Phosphor (estilo regular), tingidos na cor pedida.

Os PNGs ficam em recursos/phosphor/ui e são gerados a partir dos SVGs oficiais;
a mesma imagem serve para botões e navegação em qualquer tamanho.
"""
from functools import lru_cache
from pathlib import Path
from PIL import Image

PASTA = Path(__file__).resolve().parent / 'recursos' / 'phosphor' / 'ui'


@lru_cache(maxsize=96)
def desenhar(nome, tamanho=20, cor='#191916'):
    arquivo = PASTA / f'{nome}.png'
    if not arquivo.exists():
        arquivo = PASTA / 'info.png'
    with Image.open(arquivo) as original:
        alpha = original.convert('RGBA').resize((tamanho, tamanho), Image.Resampling.LANCZOS).getchannel('A')
    imagem = Image.new('RGBA', (tamanho, tamanho), cor)
    imagem.putalpha(alpha)
    return imagem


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
