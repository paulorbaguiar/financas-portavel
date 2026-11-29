"""Cartões de crédito: só nome e cor. Compras e assinaturas apontam para eles, sem obrigação."""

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

    def salvar(self, nome, cor, identificador=None):
        nome = (nome or '').strip()
        if not 1 <= len(nome) <= 40:
            raise ValueError('Dê um nome ao cartão, com até 40 caracteres.')
        cor = validar_cor_cartao(cor)
        with self.conexao:
            if identificador is None:
                ordem = self.conexao.execute('SELECT COALESCE(MAX(ordem)+1, 0) FROM cartoes').fetchone()[0]
                return self.conexao.execute('INSERT INTO cartoes(nome, cor, ordem) VALUES (?,?,?)', (nome, cor, ordem)).lastrowid
            self.obter(identificador)
            self.conexao.execute('UPDATE cartoes SET nome=?, cor=? WHERE id=?', (nome, cor, identificador))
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
