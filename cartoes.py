"""Cartões de crédito: nome, cor e dia de vencimento da fatura.

Compras e assinaturas apontam para eles, sem obrigação. Com o dia definido, as
parcelas em aberto das compras do cartão vencem nele; as pagas nunca mudam.
"""
from calendar import monthrange
from datetime import date

# Paleta semi-pastel: viva o bastante para parecer um cartão, suave o bastante para o fundo escuro.
CORES_CARTAO = {
    'Lavanda': '#b8a9ec',
    'Pêssego': '#f4b99b',
    'Menta': '#94d6bd',
    'Céu': '#9cc8f0',
    'Rosa': '#f0a8c6',
    'Areia': '#ebcf96',
    'Sálvia': '#b3cc98',
    'Coral': '#f29f96',
    'Lilás': '#d6a8e6',
    'Turquesa': '#8fd3d6',
    # Preto e branco suavizados: grafite quente e marfim, no mesmo tom da paleta.
    'Preto': '#3a3734',
    'Branco': '#f3eee4',
}
PADRAO = [('Cartão 1', 'Lavanda'), ('Cartão 2', 'Pêssego'), ('Cartão 3', 'Menta'), ('Cartão 4', 'Céu')]


def validar_cor_cartao(nome):
    if nome not in CORES_CARTAO:
        raise ValueError('Selecione uma cor da paleta de cartões.')
    return nome


def validar_dia(valor):
    """'' ou None deixa o cartão sem dia: cada compra segue com a própria data."""
    if valor in (None, ''):
        return None
    try:
        dia = int(valor)
        if not 1 <= dia <= 31:
            raise ValueError()
    except (TypeError, ValueError):
        raise ValueError('Informe um dia de vencimento entre 1 e 31.') from None
    return dia


def no_mes(ano, mes, dia, somar=0):
    """O dia pedido, meses adiante; meses curtos usam o último dia."""
    ano, mes = divmod(ano * 12 + mes - 1 + somar, 12)
    if ano > 9999:
        raise ValueError('O cronograma ultrapassa o ano 9999.')
    return date(ano, mes + 1, min(dia, monthrange(ano, mes + 1)[1]))


def primeira_fatura(compra, mes, dia):
    """Vencimento do cartão no mês escolhido, ou no primeiro possível se cair antes da compra."""
    for vence in (no_mes(mes.year, mes.month, dia), no_mes(compra.year, compra.month, dia)):
        if vence >= compra:
            return vence
    return no_mes(compra.year, compra.month, dia, 1)


def fatura_sugerida(compra, dia):
    """O próximo vencimento depois da compra."""
    vence = no_mes(compra.year, compra.month, dia)
    return vence if vence > compra else no_mes(compra.year, compra.month, dia, 1)


def dia_do_cartao(conexao, identificador):
    r = conexao.execute('SELECT vencimento FROM cartoes WHERE id=?', (identificador,)).fetchone()
    return r[0] if r else None


def planejar(compra, parcelas, dia):
    """(primeiro vencimento, {id da parcela em aberto: vencimento}) no dia do cartão.

    Cada parcela fica no mês que o cronograma da compra lhe dá. Com a primeira já
    paga, o primeiro vencimento é histórico e só marca o mês de partida. Sem isso, a
    conta parte sempre da data escolhida para a compra, e não da última empurrada por um
    dia de cartão: trocar o dia e voltar devolve as mesmas datas.
    """
    inicio = date.fromisoformat(compra['primeiro_vencimento'])
    if not any(p['numero'] == 1 and p['data_pagamento'] for p in parcelas):
        escolhido = date.fromisoformat(compra['primeiro_escolhido'] or compra['primeiro_vencimento'])
        inicio = primeira_fatura(date.fromisoformat(compra['data_compra']), escolhido, dia)
    return inicio.isoformat(), {
        p['id']: no_mes(inicio.year, inicio.month, dia, p['numero'] - 1).isoformat()
        for p in parcelas if not p['data_pagamento']}


def alinhar(conexao, compra_id):
    """Leva as parcelas em aberto ao vencimento do cartão. Quem chama abre a transação."""
    compra = conexao.execute('SELECT * FROM compras WHERE id=?', (compra_id,)).fetchone()
    dia = dia_do_cartao(conexao, compra['cartao_id'])
    if dia is None or compra['cancelada']:
        return
    parcelas = conexao.execute('SELECT * FROM parcelas WHERE compra_id=?', (compra_id,)).fetchall()
    primeiro, datas = planejar(compra, parcelas, dia)
    conexao.execute('''UPDATE compras SET primeiro_escolhido=COALESCE(primeiro_escolhido, primeiro_vencimento),
        primeiro_vencimento=? WHERE id=?''', (primeiro, compra_id))
    conexao.executemany('UPDATE parcelas SET vencimento=? WHERE id=?', [(v, i) for i, v in datas.items()])


class Cartoes:
    def __init__(self, conexao):
        self.conexao = conexao
        existia = conexao.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='cartoes'").fetchone()
        with conexao:
            conexao.execute('''CREATE TABLE IF NOT EXISTS cartoes (
                id INTEGER PRIMARY KEY,
                nome TEXT NOT NULL CHECK(length(trim(nome)) BETWEEN 1 AND 40),
                cor TEXT NOT NULL,
                ordem INTEGER NOT NULL DEFAULT 0)''')
            # Vazio nos cartões que já existiam: nenhuma data muda até o dono informar o dia.
            if 'vencimento' not in {r[1] for r in conexao.execute('PRAGMA table_info(cartoes)')}:
                conexao.execute('ALTER TABLE cartoes ADD COLUMN vencimento INTEGER CHECK(vencimento BETWEEN 1 AND 31)')
            # Os quatro cartões iniciais surgem uma única vez; excluídos não voltam.
            if not existia:
                for ordem, (nome, cor) in enumerate(PADRAO):
                    conexao.execute('INSERT INTO cartoes(nome, cor, ordem) VALUES (?,?,?)', (nome, cor, ordem))
            for tabela in ('compras', 'assinaturas'):
                colunas = {r[1] for r in conexao.execute(f'PRAGMA table_info({tabela})')}
                if colunas and 'cartao_id' not in colunas:
                    conexao.execute(f'ALTER TABLE {tabela} ADD COLUMN cartao_id INTEGER REFERENCES cartoes(id) ON DELETE SET NULL')

    def listar(self):
        return self.conexao.execute('SELECT * FROM cartoes ORDER BY ordem, id').fetchall()

    def obter(self, identificador):
        r = self.conexao.execute('SELECT * FROM cartoes WHERE id=?', (identificador,)).fetchone()
        if r is None:
            raise ValueError('Cartão não encontrado.')
        return r

    def compras_ativas(self, identificador):
        return self.conexao.execute('SELECT * FROM compras WHERE cartao_id=? AND cancelada=0', (identificador,)).fetchall()

    def impacto(self, identificador, vencimento):
        """O que mudaria nas compras do cartão com este dia: compras, parcelas e novas vencidas."""
        dia = validar_dia(vencimento)
        total = dict(compras=0, parcelas=0, vencidas=0)
        if dia is None:
            return total
        hoje = date.today().isoformat()
        for compra in self.compras_ativas(identificador):
            parcelas = self.conexao.execute('SELECT * FROM parcelas WHERE compra_id=?', (compra['id'],)).fetchall()
            _, datas = planejar(compra, parcelas, dia)
            mudam = [p for p in parcelas if datas.get(p['id'], p['vencimento']) != p['vencimento']]
            total['compras'] += bool(mudam)
            total['parcelas'] += len(mudam)
            total['vencidas'] += sum(datas[p['id']] < hoje <= p['vencimento'] for p in mudam)
        return total

    def salvar(self, nome, cor, identificador=None, **campos):
        """Sem `vencimento` nos campos, o dia do cartão fica como está."""
        nome = (nome or '').strip()
        if not 1 <= len(nome) <= 40:
            raise ValueError('Dê um nome ao cartão, com até 40 caracteres.')
        cor = validar_cor_cartao(cor)
        dia = validar_dia(campos.get('vencimento'))
        with self.conexao:
            if identificador is None:
                ordem = self.conexao.execute('SELECT COALESCE(MAX(ordem)+1, 0) FROM cartoes').fetchone()[0]
                return self.conexao.execute('INSERT INTO cartoes(nome, cor, ordem, vencimento) VALUES (?,?,?,?)', (nome, cor, ordem, dia)).lastrowid
            self.obter(identificador)
            self.conexao.execute('UPDATE cartoes SET nome=?, cor=? WHERE id=?', (nome, cor, identificador))
            if 'vencimento' in campos:
                self.conexao.execute('UPDATE cartoes SET vencimento=? WHERE id=?', (dia, identificador))
                if dia is not None:
                    for compra in self.compras_ativas(identificador):
                        alinhar(self.conexao, compra['id'])
            return identificador

    def excluir(self, identificador):
        """As compras e assinaturas do cartão continuam, apenas sem cartão."""
        self.obter(identificador)
        with self.conexao:
            for tabela in ('compras', 'assinaturas'):
                if self.conexao.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (tabela,)).fetchone():
                    self.conexao.execute(f'UPDATE {tabela} SET cartao_id=NULL WHERE cartao_id=?', (identificador,))
            self.conexao.execute('DELETE FROM cartoes WHERE id=?', (identificador,))

    def uso(self, identificador):
        contar = lambda tabela: self.conexao.execute(f'SELECT COUNT(*) FROM {tabela} WHERE cartao_id=?', (identificador,)).fetchone()[0]
        return contar('compras'), contar('assinaturas')


def ler_cartao(conexao, valor):
    """'' ou None significa sem cartão; qualquer outro valor precisa existir."""
    if valor in (None, ''):
        return None
    try:
        identificador = int(valor)
    except (TypeError, ValueError):
        raise ValueError('Selecione um cartão da lista.') from None
    if conexao.execute('SELECT 1 FROM cartoes WHERE id=?', (identificador,)).fetchone() is None:
        raise ValueError('Selecione um cartão da lista.')
    return identificador
