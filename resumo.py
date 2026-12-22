"""Resumo calculado a partir dos registros, sem alterar pagamentos."""
from collections import OrderedDict
from datetime import date, timedelta


def calcular(banco, hoje=None):
    hoje = hoje or date.today()
    fim = hoje + timedelta(days=30)
    resultado = dict(total=0, base=0, pago=0, saldo=0, descontos=0, juros_pagos=0,
                     juros_previstos=0, pendentes=0, quitadas=0, antecipadas=0,
                     vencidas=0, valor_vencido=0, proximas=0, valor_proximo=0,
                     compras=[], meses={}, reembolsos=0, pago_canceladas=0)
    for compra in banco.listar():
        parcelas = banco.parcelas(compra['id'])
        abertas = [p for p in parcelas if p['data_pagamento'] is None]
        pagas = [p for p in parcelas if p['data_pagamento'] is not None]
        saldo = sum(p['valor'] for p in abertas)
        pago = sum(p['valor_pago'] for p in pagas)
        descontos = sum(p['valor'] - p['valor_pago'] for p in pagas)
        # Convenção explícita: desconto reduz primeiro os juros da parcela.
        juros_pagos = sum(max(0, p['juros'] - (p['valor'] - p['valor_pago'])) for p in pagas)
        if compra['cancelada']:
            resultado['reembolsos'] += compra['reembolso']
            resultado['pago_canceladas'] += pago
            resultado['compras'].append(dict(id=compra['id'],descricao=compra['descricao'],
                quantidade=len(parcelas),quitadas=len(pagas),faltam=0,saldo=0,pago=pago,
                juros_pagos=juros_pagos,proximo=None,valor_proximo=None,termino=None,vencidas=0,situacao='Cancelada'))
            continue
        resultado['total'] += compra['valor_total']
        resultado['base'] += compra['valor_base']
        resultado['juros_previstos'] += compra['valor_total'] - compra['valor_base']
        resultado['pago'] += pago
        resultado['saldo'] += saldo
        resultado['descontos'] += descontos
        resultado['juros_pagos'] += juros_pagos
        resultado['pendentes'] += len(abertas)
        resultado['quitadas'] += len(pagas)
        resultado['antecipadas'] += sum(p['data_pagamento'] < p['vencimento'] for p in pagas)
        for p in abertas:
            vencimento = date.fromisoformat(p['vencimento'])
            if vencimento < hoje:
                resultado['vencidas'] += 1
                resultado['valor_vencido'] += p['valor']
            elif vencimento <= fim:
                resultado['proximas'] += 1
                resultado['valor_proximo'] += p['valor']
            mes = p['vencimento'][:7]
            grupo = resultado['meses'].setdefault(mes, dict(quantidade=0, valor=0))
            grupo['quantidade'] += 1
            grupo['valor'] += p['valor']
        proxima=min(abertas,key=lambda p:(p['vencimento'],p['numero']),default=None)
        resultado['compras'].append(dict(id=compra['id'], descricao=compra['descricao'],
            quantidade=len(parcelas), quitadas=len(pagas), faltam=len(abertas), saldo=saldo,
            pago=pago, juros_pagos=juros_pagos,
            proximo=proxima['vencimento'] if proxima else None,
            valor_proximo=proxima['valor'] if proxima else None,
            termino=max((p['vencimento'] for p in abertas), default=None),
            vencidas=sum(p['vencimento'] < hoje.isoformat() for p in abertas),
            situacao='Concluída' if not abertas else
                'Perto de terminar' if len(abertas) <= min(3, len(pagas)) else 'Em andamento'))
    # O que vence antes vem antes: as vencidas abrem a lista e as encerradas fecham.
    resultado['compras'].sort(key=lambda c: (c['proximo'] is None, c['proximo'] or '', c['descricao']))
    return resultado


def mensal(banco, ano, mes, hoje=None):
    """Agrupa por vencimento; pagamento antecipado quita o mês original."""
    hoje = hoje or date.today()
    inicio = date(ano, mes, 1).isoformat()
    prefixo = inicio[:7]
    r = dict(total=0, pago=0, saldo=0, descontos=0, quantidade=0, quitadas=0,
             atrasados_anteriores=0)
    for compra in banco.listar():
        if compra['cancelada']: continue
        for p in banco.parcelas(compra['id']):
            if p['data_pagamento'] is None and p['vencimento'] < inicio and p['vencimento'] < hoje.isoformat():
                r['atrasados_anteriores'] += p['valor']
            if p['vencimento'][:7] != prefixo:
                continue
            r['total'] += p['valor']
            r['quantidade'] += 1
            if p['data_pagamento'] is None:
                r['saldo'] += p['valor']
            else:
                r['quitadas'] += 1
                r['pago'] += p['valor_pago']
                r['descontos'] += p['valor'] - p['valor_pago']
    return r


def vencido_antes(banco, periodo, hoje=None):
    """O que ficou em aberto de meses anteriores ao período."""
    return banco.conexao.execute("""
        SELECT coalesce(sum(p.valor),0) FROM parcelas p JOIN compras c ON c.id=p.compra_id
        WHERE c.cancelada=0 AND p.data_pagamento IS NULL AND p.vencimento<? AND p.vencimento<?""",
        (periodo.isoformat(),(hoje or date.today()).isoformat())).fetchone()[0]


def mes_por_compra(banco, periodo):
    """Parcelas que vencem no mês, por compra: a composição do card da Visão geral."""
    return banco.conexao.execute("""
        SELECT p.id,p.numero,p.valor,p.data_pagamento,c.descricao,c.quantidade,c.accent,c.icone
        FROM parcelas p JOIN compras c ON c.id=p.compra_id
        WHERE c.cancelada=0 AND p.vencimento BETWEEN ? AND ? ORDER BY p.valor DESC,p.id""",
        (periodo.isoformat(),periodo.isoformat()[:7]+'-31')).fetchall()


def meses_por_compra(banco, periodo, antes=5, depois=6):
    """Meses em volta do período: pago pela data do pagamento, a pagar pelo vencimento."""
    indice=(periodo.year-1)*12+periodo.month-1
    meses=OrderedDict()
    for i in range(max(0,indice-antes),min(9999*12-1,indice+depois)+1):
        ano,mes=divmod(i,12)
        meses[date(ano+1,mes+1,1).isoformat()[:7]]=dict(contratado=0,pago=0,aberto=0,partes={})
    limites=(next(iter(meses))+'-01',next(reversed(meses))+'-31')
    conexao=banco.conexao
    for mes,valor in conexao.execute("""
            SELECT substr(data_compra,1,7),sum(valor_total) FROM compras
            WHERE cancelada=0 AND data_compra BETWEEN ? AND ? GROUP BY 1""",limites):
        meses[mes]['contratado']=valor
    # Pagamentos de compras canceladas continuam sendo dinheiro que saiu, como em panorama().
    for tipo,consulta in (('pago',"""
            SELECT substr(p.data_pagamento,1,7),sum(p.valor_pago),c.id,c.accent
            FROM parcelas p JOIN compras c ON c.id=p.compra_id
            WHERE p.data_pagamento BETWEEN ? AND ? GROUP BY 1,c.id ORDER BY c.id"""),('aberto',"""
            SELECT substr(p.vencimento,1,7),sum(p.valor),c.id,c.accent
            FROM parcelas p JOIN compras c ON c.id=p.compra_id
            WHERE c.cancelada=0 AND p.data_pagamento IS NULL AND p.vencimento BETWEEN ? AND ?
            GROUP BY 1,c.id ORDER BY c.id""")):
        for mes,valor,compra,accent in conexao.execute(consulta,limites):
            meses[mes][tipo]+=valor
            meses[mes]['partes'].setdefault(compra,dict(compra=compra,accent=accent,pago=0,aberto=0))[tipo]=valor
    return [dict(m,mes=mes,partes=[m['partes'][c] for c in sorted(m['partes'])]) for mes,m in meses.items()]


def panorama(banco, periodo):
    """Compras pela contratação e desembolsos pela data efetiva do pagamento."""
    indice=(periodo.year-1)*12+periodo.month-1
    meses=[]
    for i in range(max(0,indice-5),indice+1):
        ano,mes=divmod(i,12)
        meses.append(date(ano+1,mes+1,1).isoformat()[:7])
    inicio,fim=meses[0]+'-01',meses[-1]+'-31'
    conexao=banco.conexao
    compras=dict(conexao.execute("""
        SELECT substr(data_compra,1,7),sum(valor_total) FROM compras
        WHERE cancelada=0 AND data_compra BETWEEN ? AND ? GROUP BY 1""",(inicio,fim)))
    pagamentos=dict(conexao.execute("""
        SELECT substr(data_pagamento,1,7),sum(valor_pago) FROM parcelas
        WHERE data_pagamento BETWEEN ? AND ? GROUP BY 1""",(inicio,fim)))
    saldo,do_mes=conexao.execute("""
        SELECT coalesce(sum(p.valor),0),
               coalesce(sum(CASE WHEN p.vencimento BETWEEN ? AND ? THEN p.valor ELSE 0 END),0)
        FROM parcelas p JOIN compras c ON c.id=p.compra_id
        WHERE c.cancelada=0 AND p.data_pagamento IS NULL""",(periodo.isoformat(),fim)).fetchone()
    return [(mes,compras.get(mes,0),pagamentos.get(mes,0)) for mes in meses],saldo,do_mes
