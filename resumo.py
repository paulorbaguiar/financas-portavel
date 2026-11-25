"""Resumo calculado a partir dos registros, sem alterar pagamentos."""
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
                juros_pagos=juros_pagos,proximo=None,termino=None,situacao='Cancelada'))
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
        resultado['compras'].append(dict(id=compra['id'], descricao=compra['descricao'],
            quantidade=len(parcelas), quitadas=len(pagas), faltam=len(abertas), saldo=saldo,
            pago=pago, juros_pagos=juros_pagos,
            proximo=min((p['vencimento'] for p in abertas), default=None),
            termino=max((p['vencimento'] for p in abertas), default=None),
            situacao='Concluída' if not abertas else 'Perto de terminar' if len(abertas) <= 3 else 'Em andamento'))
    resultado['compras'].sort(key=lambda c: (c['faltam'] == 0, c['faltam'], c['descricao']))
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
