from acentos import validar_cor
"""Cadastro local. Dinheiro sempre armazenado em centavos."""
import re
from imagens import preparar_imagem
import sqlite3
from datetime import datetime, date
from calendar import monthrange
from decimal import Decimal
from pathlib import Path
from icones_compras import validar_icone
from cartoes import Cartoes, alinhar, dia_do_cartao, ler_cartao, primeira_fatura


def dinheiro(texto):
    texto = texto.strip().removeprefix('R$').strip()
    if not re.fullmatch(r'(?:\d+|\d{1,3}(?:\.\d{3})+)(?:,\d{1,2})?', texto):
        raise ValueError('Informe valores como 1500 ou 1.500,50, sem sinal negativo.')
    valor = int(Decimal(texto.replace('.', '').replace(',', '.')) * 100)
    if not 0 < valor <= 99999999999:
        raise ValueError('O valor deve ser maior que zero e menor que R$ 1 bilhão.')
    return valor


def moeda(centavos):
    return 'R$ ' + f'{centavos // 100:,}'.replace(',', '.') + f',{centavos % 100:02d}'


def valor_editavel(centavos):
    return f'{centavos // 100},{centavos % 100:02d}'


def validar(campos):
    descricao = campos['descricao'].strip()
    if not descricao or len(descricao) > 150:
        raise ValueError('Preencha a descrição com até 150 caracteres.')
    base = dinheiro(campos['valor_base'])
    total = dinheiro(campos['valor_total']) if campos['valor_total'].strip() else base
    if total < base:
        raise ValueError('O total com juros não pode ser menor que o valor sem juros.')
    try:
        quantidade = int(campos['quantidade'])
        if not 1 <= quantidade <= 600:
            raise ValueError()
    except ValueError:
        raise ValueError('A quantidade de parcelas deve ser um inteiro de 1 a 600.') from None
    if total < quantidade:
        raise ValueError('Cada parcela precisa ter pelo menos um centavo.')
    datas = []
    for chave, rotulo in [('data_compra', 'Data da compra'), ('primeiro_vencimento', 'Primeiro vencimento')]:
        texto = campos[chave].strip()
        try:
            if not re.fullmatch(r'\d{2}/\d{2}/\d{4}', texto):
                raise ValueError()
            datas.append(datetime.strptime(texto, '%d/%m/%Y').date().isoformat())
        except ValueError:
            raise ValueError(f'{rotulo}: use uma data válida no formato DD/MM/AAAA.') from None
    if datas[1] < datas[0]:
        raise ValueError('O primeiro vencimento não pode ser anterior à compra.')
    return (descricao, datas[0], base, total, quantidade, datas[1])


class Banco:
    def __init__(self, caminho):
        Path(caminho).parent.mkdir(parents=True, exist_ok=True)
        self.conexao = sqlite3.connect(caminho)
        self.conexao.row_factory = sqlite3.Row
        self.conexao.execute('PRAGMA foreign_keys=ON')
        with self.conexao:
            self.conexao.execute('''CREATE TABLE IF NOT EXISTS compras (
                id INTEGER PRIMARY KEY,
                descricao TEXT NOT NULL,
                data_compra TEXT NOT NULL,
                valor_base INTEGER NOT NULL CHECK(valor_base > 0),
                valor_total INTEGER NOT NULL CHECK(valor_total >= valor_base),
                quantidade INTEGER NOT NULL CHECK(quantidade BETWEEN 1 AND 600),
                primeiro_vencimento TEXT NOT NULL
            )''')
            self.conexao.execute('''CREATE TABLE IF NOT EXISTS parcelas (
                id INTEGER PRIMARY KEY, compra_id INTEGER NOT NULL REFERENCES compras(id),
                numero INTEGER NOT NULL, vencimento TEXT NOT NULL,
                valor INTEGER NOT NULL CHECK(valor > 0), juros INTEGER NOT NULL CHECK(juros >= 0),
                data_pagamento TEXT, valor_pago INTEGER,
                UNIQUE(compra_id, numero),
                CHECK((data_pagamento IS NULL AND valor_pago IS NULL) OR
                      (data_pagamento IS NOT NULL AND valor_pago >= 0 AND valor_pago <= valor))
            )''')
            colunas = {r['name'] for r in self.conexao.execute('PRAGMA table_info(compras)')}
            if 'accent' not in colunas:
                self.conexao.execute("ALTER TABLE compras ADD COLUMN accent TEXT NOT NULL DEFAULT 'Branco'")
            if 'imagem' not in colunas:
                self.conexao.execute('ALTER TABLE compras ADD COLUMN imagem BLOB')
            if 'cancelada' not in colunas:
                self.conexao.execute('ALTER TABLE compras ADD COLUMN cancelada INTEGER NOT NULL DEFAULT 0 CHECK(cancelada IN (0,1))')
            if 'reembolso' not in colunas:
                self.conexao.execute('ALTER TABLE compras ADD COLUMN reembolso INTEGER NOT NULL DEFAULT 0 CHECK(reembolso >= 0)')
            if 'icone' not in colunas:
                self.conexao.execute("ALTER TABLE compras ADD COLUMN icone TEXT NOT NULL DEFAULT ''")
            # A data que a pessoa escolheu, antes de o dia do cartão mexer nela. Vazia nas compras antigas.
            if 'primeiro_escolhido' not in colunas:
                self.conexao.execute('ALTER TABLE compras ADD COLUMN primeiro_escolhido TEXT')
            self.cartoes = Cartoes(self.conexao)
            for compra in self.listar():
                if not self.parcelas(compra['id']):
                    self.gerar(compra)

    def salvar(self, campos, identificador=None):
        accent = validar_cor(campos.get('accent','Branco'))
        campos, escolhido = self.no_vencimento_do_cartao(campos, identificador)
        valores = validar(campos)
        imagem = preparar_imagem(campos.get('imagem')) if 'imagem' in campos else None
        icone = validar_icone(campos['icone']) if 'icone' in campos else ''
        cartao = ler_cartao(self.conexao, campos.get('cartao'))
        with self.conexao:
            if identificador is None:
                identificador = self.conexao.execute('INSERT INTO compras (descricao, data_compra, valor_base, valor_total, quantidade, primeiro_vencimento) VALUES (?, ?, ?, ?, ?, ?)', valores).lastrowid
                self.gerar(self.conexao.execute('SELECT * FROM compras WHERE id=?', (identificador,)).fetchone())
                if 'accent' in campos:
                    self.conexao.execute('UPDATE compras SET accent=? WHERE id=?',(accent,identificador))
                if 'imagem' in campos:
                    self.conexao.execute('UPDATE compras SET imagem=? WHERE id=?',(imagem,identificador))
                if 'icone' in campos:
                    self.conexao.execute('UPDATE compras SET icone=? WHERE id=?',(icone,identificador))
                if 'cartao' in campos:
                    self.conexao.execute('UPDATE compras SET cartao_id=? WHERE id=?',(cartao,identificador))
                self.conexao.execute('UPDATE compras SET primeiro_escolhido=? WHERE id=?',(escolhido,identificador))
                alinhar(self.conexao, identificador)
                return identificador
            anterior = self.conexao.execute('SELECT * FROM compras WHERE id=?', (identificador,)).fetchone()
            if anterior is None:
                raise ValueError('Compra não encontrada.')
            if anterior['cancelada']:
                raise ValueError('Compra cancelada: apenas o reembolso pode ser atualizado.')
            parcelas = self.parcelas(identificador)
            mudou = tuple(anterior[k] for k in ('valor_base','valor_total','quantidade','primeiro_vencimento')) != valores[2:]
            pagas = [p for p in parcelas if p['data_pagamento']]
            if any(p['data_pagamento'] < valores[1] or p['vencimento'] < valores[1] for p in pagas):
                raise ValueError('A data da compra não pode ser posterior às parcelas já pagas.')
            if not mudou and any(p['vencimento'] < valores[1] for p in parcelas):
                raise ValueError('A data da compra não pode ser posterior aos vencimentos.')
            self.conexao.execute('UPDATE compras SET descricao=?, data_compra=?, valor_base=?, valor_total=?, quantidade=?, primeiro_vencimento=? WHERE id=?', (*valores, identificador))
            if mudou:
                n = valores[4]
                if any(p['numero'] > n for p in pagas):
                    raise ValueError('A quantidade não pode excluir uma parcela já paga.')
                restante = valores[3] - sum(p['valor'] for p in pagas)
                juros = valores[3] - valores[2] - sum(p['juros'] for p in pagas)
                abertas = n - len(pagas)
                if juros < 0 or juros > restante or restante < abertas or (not abertas and (restante or juros)):
                    raise ValueError('Os novos valores devem comportar as parcelas já pagas e as restantes.')
                self.conexao.execute('DELETE FROM parcelas WHERE compra_id=? AND data_pagamento IS NULL',(identificador,))
                numeros_pagos = {p['numero'] for p in pagas}
                inicio = date.fromisoformat(valores[5])
                indice_aberta = 0
                for numero in range(1,n+1):
                    if numero in numeros_pagos: continue
                    ano,mes = divmod(inicio.year*12+inicio.month-1+numero-1,12)
                    if ano > 9999: raise ValueError('O cronograma ultrapassa o ano 9999.')
                    venc = date(ano,mes+1,min(inicio.day,monthrange(ano,mes+1)[1]))
                    valor = restante//abertas + (indice_aberta < restante%abertas)
                    juro = juros//abertas + (indice_aberta < juros%abertas)
                    self.conexao.execute('INSERT INTO parcelas(compra_id,numero,vencimento,valor,juros) VALUES(?,?,?,?,?)',(identificador,numero,venc.isoformat(),valor,juro))
                    indice_aberta += 1
            if 'accent' in campos:
                self.conexao.execute('UPDATE compras SET accent=? WHERE id=?',(accent,identificador))
            if 'imagem' in campos:
                self.conexao.execute('UPDATE compras SET imagem=? WHERE id=?',(imagem,identificador))
            if 'icone' in campos:
                self.conexao.execute('UPDATE compras SET icone=? WHERE id=?',(icone,identificador))
            if 'cartao' in campos:
                self.conexao.execute('UPDATE compras SET cartao_id=? WHERE id=?',(cartao,identificador))
            self.conexao.execute('UPDATE compras SET primeiro_escolhido=? WHERE id=?',(escolhido,identificador))
            alinhar(self.conexao, identificador)
            return identificador

    def no_vencimento_do_cartao(self, campos, identificador=None):
        """Com cartão que tem dia, o primeiro vencimento informado só escolhe o mês.

        Devolve os campos e a data escolhida, que sobrevive às trocas de dia do cartão.
        """
        anterior = self.conexao.execute('SELECT * FROM compras WHERE id=?', (identificador,)).fetchone()
        cartao = ler_cartao(self.conexao, campos['cartao']) if 'cartao' in campos else anterior and anterior['cartao_id']
        dia = dia_do_cartao(self.conexao, cartao)
        if dia is None:
            return campos, None
        try:
            compra, primeiro = ler_data(campos['data_compra']), ler_data(campos['primeiro_vencimento'])
        except ValueError:
            return campos, None  # validar() explica qual data está errada
        escolhido, mes = primeiro, primeiro.isoformat()[:7]
        if anterior:
            antes = anterior['primeiro_escolhido'] or anterior['primeiro_vencimento']
            # Salvar sem trocar o mês mantém a escolha, mesmo que o cartão a tenha empurrado.
            if mes in (antes[:7], anterior['primeiro_vencimento'][:7]):
                escolhido = date.fromisoformat(antes)
        if (anterior and anterior['primeiro_vencimento'][:7] == mes
                and any(p['numero'] == 1 and p['data_pagamento'] for p in self.parcelas(identificador))):
            primeiro = date.fromisoformat(anterior['primeiro_vencimento'])
        else:
            primeiro = primeira_fatura(compra, escolhido, dia)
        return {**campos, 'primeiro_vencimento': primeiro.strftime('%d/%m/%Y')}, escolhido.isoformat()

    def definir_imagem(self, identificador, dados):
        imagem = preparar_imagem(dados)
        with self.conexao:
            cursor = self.conexao.execute('UPDATE compras SET imagem=? WHERE id=?',(imagem,identificador))
            if not cursor.rowcount: raise ValueError('Compra não encontrada.')

    def listar(self):
        return self.conexao.execute('SELECT * FROM compras ORDER BY id DESC').fetchall()

    def gerar(self, compra):
        inicio = date.fromisoformat(compra['primeiro_vencimento'])
        n = compra['quantidade']
        total, resto = divmod(compra['valor_total'], n)
        juros, resto_juros = divmod(compra['valor_total'] - compra['valor_base'], n)
        for indice in range(n):
            mes = inicio.year * 12 + inicio.month - 1 + indice
            ano, mes = divmod(mes, 12)
            mes += 1
            if ano > 9999:
                raise ValueError('O cronograma ultrapassa o ano 9999.')
            vencimento = date(ano, mes, min(inicio.day, monthrange(ano, mes)[1]))
            self.conexao.execute('INSERT INTO parcelas(compra_id, numero, vencimento, valor, juros) VALUES(?,?,?,?,?)',
                                 (compra['id'], indice + 1, vencimento.isoformat(), total + (indice < resto), juros + (indice < resto_juros)))

    def parcelas(self, compra_id):
        return self.conexao.execute('SELECT * FROM parcelas WHERE compra_id=? ORDER BY numero', (compra_id,)).fetchall()

    def parcela(self, identificador):
        r = self.conexao.execute('''SELECT p.*, c.data_compra, c.cancelada, k.nome AS cartao, k.vencimento AS dia_cartao
            FROM parcelas p JOIN compras c ON c.id=p.compra_id LEFT JOIN cartoes k ON k.id=c.cartao_id WHERE p.id=?''', (identificador,)).fetchone()
        if r is None:
            raise ValueError('Parcela não encontrada.')
        return r

    def pagar(self, identificador, data_texto, valor_texto):
        p = self.parcela(identificador)
        if p['cancelada']:
            raise ValueError('Esta compra está cancelada.')
        if p['data_pagamento']:
            raise ValueError('Esta parcela já foi paga. Desfaça o pagamento antes de corrigir.')
        pagamento = ler_data(data_texto)
        if pagamento > date.today() or pagamento.isoformat() < p['data_compra']:
            raise ValueError('O pagamento deve ocorrer entre a data da compra e hoje.')
        valor = 0 if valor_texto.strip() in ('0', '0,00', '0,0') else dinheiro(valor_texto)
        if valor > p['valor']:
            raise ValueError('Nesta etapa, informe o valor previsto ou um valor menor, com desconto.')
        with self.conexao:
            self.conexao.execute('UPDATE parcelas SET data_pagamento=?, valor_pago=? WHERE id=?', (pagamento.isoformat(), valor, identificador))

    def desfazer(self, identificador):
        p = self.parcela(identificador)
        if p['cancelada']:
            raise ValueError('Esta compra está cancelada.')
        with self.conexao:
            self.conexao.execute('UPDATE parcelas SET data_pagamento=NULL, valor_pago=NULL WHERE id=?', (identificador,))
            # De volta ao aberto, a parcela segue o vencimento atual do cartão.
            alinhar(self.conexao, p['compra_id'])

    def refazer(self, paga):
        """Devolve a parcela ao registro que `desfazer` acabou de tirar, sem perder nada."""
        atual = self.parcela(paga['id'])
        if atual['cancelada'] or atual['data_pagamento']:
            raise ValueError('Esta parcela mudou. Registre o pagamento novamente.')
        with self.conexao:
            self.conexao.execute('UPDATE parcelas SET data_pagamento=?, valor_pago=?, vencimento=? WHERE id=?',
                                 (paga['data_pagamento'], paga['valor_pago'], paga['vencimento'], paga['id']))

    def vencimento(self, identificador, texto):
        p = self.parcela(identificador)
        if p['cancelada']:
            raise ValueError('Esta compra está cancelada.')
        if p['data_pagamento']:
            raise ValueError('Desfaça o pagamento antes de alterar o vencimento.')
        if p['dia_cartao']:
            raise ValueError(f'O vencimento vem do cartão {p["cartao"]}. Altere o dia no cartão.')
        novo = ler_data(texto).isoformat()
        if novo < p['data_compra']:
            raise ValueError('O vencimento não pode ser anterior à compra.')
        with self.conexao:
            self.conexao.execute('UPDATE parcelas SET vencimento=? WHERE id=?', (novo, identificador))

    def cancelar(self, identificador, reembolso_texto='0'):
        compra = self.conexao.execute('SELECT * FROM compras WHERE id=?',(identificador,)).fetchone()
        if compra is None: raise ValueError('Compra não encontrada.')
        reembolso = 0 if reembolso_texto.strip() in ('','0','0,0','0,00') else dinheiro(reembolso_texto)
        pago = sum(p['valor_pago'] or 0 for p in self.parcelas(identificador))
        if reembolso > pago:
            raise ValueError('O reembolso não pode superar os pagamentos registrados. Confira os pagamentos da compra.')
        with self.conexao:
            self.conexao.execute('UPDATE compras SET cancelada=1,reembolso=? WHERE id=?',(reembolso,identificador))

    def fechar(self):
        self.conexao.close()


def ler_data(texto):
    try:
        if not re.fullmatch(r'\d{2}/\d{2}/\d{4}', texto.strip()):
            raise ValueError()
        return datetime.strptime(texto.strip(), '%d/%m/%Y').date()
    except ValueError:
        raise ValueError('Use uma data válida no formato DD/MM/AAAA.') from None


def quando(dia, hoje=None):
    """Distância até o vencimento em palavras; longe de hoje, a data já basta."""
    faltam = (date.fromisoformat(dia) - (hoje or date.today())).days
    if faltam < 0:
        return 'Vencida há 1 dia' if faltam == -1 else f'Vencida há {-faltam} dias'
    if faltam < 2:
        return 'Amanhã' if faltam else 'Hoje'
    return f'Em {faltam} dias' if faltam <= 14 else ''


def situacao(parcela):
    if parcela['data_pagamento']:
        return 'Antecipada' if parcela['data_pagamento'] < parcela['vencimento'] else 'Paga'
    return 'Vencida' if parcela['vencimento'] < date.today().isoformat() else 'Pendente'
