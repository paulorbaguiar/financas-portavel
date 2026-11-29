from acentos import validar_cor
"""Cadastro de assinaturas e previsão de cobranças, em centavos."""
from calendar import monthrange
from datetime import date
import re
from modelo import dinheiro
from imagens import preparar_imagem
from cartoes import ler_cartao

PERIODOS = {'Mensal': 1, 'Trimestral': 3, 'Semestral': 6, 'Anual': 12}


def cobranca(registro, ano, mes):
    return date(ano, mes, min(registro['dia'], monthrange(ano, mes)[1]))


def proximas(registro, hoje=None, quantidade=6):
    if not registro['ativa']:
        return []
    hoje = hoje or date.today()
    inicio = date.fromisoformat(registro['inicio'])
    indice = inicio.year * 12 + inicio.month - 1
    atual = hoje.year * 12 + hoje.month - 1
    passo = PERIODOS[registro['tipo']]
    indice += max(0, (atual - indice) // passo) * passo
    resultado = []
    while len(resultado) < quantidade:
        ano, mes = divmod(indice, 12)
        if ano > 9999:
            break
        dia = cobranca(registro, ano, mes + 1)
        if dia >= hoje:
            resultado.append(dia)
        indice += passo
    return resultado


class Assinaturas:
    def __init__(self, conexao):
        self.conexao = conexao
        with conexao:
            conexao.execute("""CREATE TABLE IF NOT EXISTS assinaturas (
                id INTEGER PRIMARY KEY, nome TEXT NOT NULL,
                valor INTEGER NOT NULL CHECK(valor > 0),
                tipo TEXT NOT NULL CHECK(tipo IN ('Mensal','Trimestral','Semestral','Anual')),
                dia INTEGER NOT NULL CHECK(dia BETWEEN 1 AND 31),
                inicio TEXT NOT NULL, descricao TEXT NOT NULL DEFAULT '',
                prioridade TEXT NOT NULL DEFAULT '', ativa INTEGER NOT NULL DEFAULT 1
                CHECK(ativa IN (0,1)))""")

            if 'accent' not in {r['name'] for r in conexao.execute('PRAGMA table_info(assinaturas)')}:
                conexao.execute("ALTER TABLE assinaturas ADD COLUMN accent TEXT NOT NULL DEFAULT 'Branco'")
            if 'imagem' not in {r['name'] for r in conexao.execute('PRAGMA table_info(assinaturas)')}:
                conexao.execute('ALTER TABLE assinaturas ADD COLUMN imagem BLOB')
            if 'cartao_id' not in {r['name'] for r in conexao.execute('PRAGMA table_info(assinaturas)')}:
                conexao.execute('ALTER TABLE assinaturas ADD COLUMN cartao_id INTEGER REFERENCES cartoes(id) ON DELETE SET NULL')

    def listar(self):
        return self.conexao.execute('SELECT * FROM assinaturas ORDER BY ativa DESC, nome COLLATE NOCASE, id').fetchall()

    def obter(self, identificador):
        r = self.conexao.execute('SELECT * FROM assinaturas WHERE id=?', (identificador,)).fetchone()
        if r is None:
            raise ValueError('Assinatura não encontrada.')
        return r

    def salvar(self, campos, identificador=None):
        accent = validar_cor(campos.get('accent','Branco'))
        imagem = preparar_imagem(campos.get('imagem')) if 'imagem' in campos else None
        nome = campos['nome'].strip()
        if not nome or len(nome) > 150:
            raise ValueError('Informe o nome do serviço, com até 150 caracteres.')
        valor = dinheiro(campos['valor'])
        tipo = campos['tipo']
        if tipo not in PERIODOS:
            raise ValueError('Selecione a periodicidade da assinatura.')
        try:
            dia = int(campos['dia'])
            if not 1 <= dia <= 31:
                raise ValueError()
        except ValueError:
            raise ValueError('Informe um dia de pagamento entre 1 e 31.') from None
        try:
            texto = campos['inicio'].strip()
            if not re.fullmatch(r'\d{2}/\d{4}', texto):
                raise ValueError()
            mes, ano = map(int, texto.split('/'))
            inicio = date(ano, mes, 1).isoformat()
        except ValueError:
            raise ValueError('Informe o mês da primeira cobrança no formato MM/AAAA.') from None
        descricao = campos.get('descricao', '').strip()
        prioridade = campos.get('prioridade', '').strip()
        if prioridade not in ('', 'Alta', 'Média', 'Baixa'):
            raise ValueError('Selecione a prioridade Alta, Média ou Baixa.')
        if len(descricao) > 2000 or len(prioridade) > 100:
            raise ValueError('Use até 2000 caracteres na descrição e 100 na prioridade.')
        valores = (nome, valor, tipo, dia, inicio, descricao, prioridade)
        cartao = ler_cartao(self.conexao, campos.get('cartao'))
        with self.conexao:
            if identificador is None:
                identificador = self.conexao.execute('INSERT INTO assinaturas (nome,valor,tipo,dia,inicio,descricao,prioridade) VALUES (?,?,?,?,?,?,?)', valores).lastrowid
            else:
                self.obter(identificador)
                self.conexao.execute('UPDATE assinaturas SET nome=?,valor=?,tipo=?,dia=?,inicio=?,descricao=?,prioridade=? WHERE id=?', (*valores, identificador))
            if 'accent' in campos:
                self.conexao.execute('UPDATE assinaturas SET accent=? WHERE id=?',(accent,identificador))
            if 'imagem' in campos:
                self.conexao.execute('UPDATE assinaturas SET imagem=? WHERE id=?',(imagem,identificador))
            if 'cartao' in campos:
                self.conexao.execute('UPDATE assinaturas SET cartao_id=? WHERE id=?',(cartao,identificador))
        return identificador

    def definir_ativa(self, identificador, ativa):
        self.obter(identificador)
        with self.conexao:
            self.conexao.execute('UPDATE assinaturas SET ativa=? WHERE id=?', (int(ativa), identificador))

    def totais(self):
        mensal = anual = 0
        for tipo, valor in self.conexao.execute('SELECT tipo, valor FROM assinaturas WHERE ativa=1'):
            if tipo == 'Mensal':
                mensal += valor
            anual += valor * (12 // PERIODOS[tipo])
        return mensal, anual
