# AGENTS.md

Instruções para agentes de código (Codex, Claude e outros) neste repositório.

## O que é o app

App desktop de finanças pessoais em Python + Tkinter, com SQLite local. Controla compras parceladas, assinaturas e cartões de crédito. Roda no Mac do dono. Código, nomes e textos da interface são em português; siga o mesmo idioma.

Dependências: Python 3 com tkinter e `Pillow>=10` (`requirements.txt`). Nenhuma chamada de rede em execução.

## Estrutura

Tudo fica na raiz, sem pacotes.

- `app.py`: janela principal, navegação e ponto de entrada (`python app.py`).
- `modelo.py`: classe `Banco` (SQLite). Dinheiro sempre em centavos (inteiros).
- `assinaturas.py`, `cartoes.py`, `resumo.py`, `imagens.py`: regras de negócio sem UI.
- `*_ui.py`, `tabela_parcelas.py`, `ui_basica.py`, `avisos.py`, `efeitos.py`, `tema.py`: telas e componentes.
- `material_ui.py`: tema ativo (creme, superfícies planas). `neumorfismo.py` só reexporta, por compatibilidade.
- `editorial_ui.py`: resumo, abertura colorida dos detalhes (`Abre`) e linhas de consulta compartilhados; `Lista(..., cartas=True)` liga as linhas em cards.
- `identidade_ui.py`: a cor e o ícone da compra em uso: `Bolha`, `Parcelinhas` (um traço por parcela) e `Historico` (gráfico mês a mês).
- `avisos_rapidos.py`: `AvisoRapido`, a pílula no pé da janela com a ação de desfazer (`app.avisar`).
- `folha.py`: formulários dentro da janela. `Folha` (`app.abrir_folha`) ocupa a página; `Faixa` (`app.abrir_faixa`) sobe do pé para ações de um ou dois campos.
- `formas.py`: cantos lisos. Use `forma`, `disco` e `cantos` em vez de `create_polygon`/`create_oval`: o Canvas do Tk arredonda os pontos para o pixel inteiro e a curva sai serrilhada em tela comum.
- `movimento.py`: motor de animação. `abertura.py` + `logo.py`: abertura animada.
- `fonte.py`, `icones_ui.py`, `icones_compras.py`, `acentos.py`: tipografia, ícones e cores das cartas.
- `recursos/phosphor/`: ícones Phosphor (MIT) já renderizados em PNG.
- `testes*.py`: testes `unittest`, um arquivo por área.

## Rodar

```sh
python3 -m venv .venv && source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

O banco vem de `$FINANCAS_DADOS/compras.sqlite3`, ou `dados/compras.sqlite3` se a variável não existir. Para testar à mão, aponte `FINANCAS_DADOS` para uma pasta temporária.

## Testes

No Linux (sandbox), instale `python3-tk` e `python3-pil.imagetk` via apt e rode um arquivo por vez, com display virtual:

```sh
xvfb-run -a python3.12 -m unittest testes_movimento
```

Rode os arquivos que a mudança toca e, antes do PR, todos os `testes*.py`, um a um. Mensagens `invalid command name ... ("after" script)` no stderr são ruído de fechamento do Tk, não falha. Os testes usam bancos temporários; nunca o banco real.

## Convenções

- **Animações** passam por `movimento.py` (`Relogio`, `tween`, `Mola`, `Palco`, durações `MICRO`/`CURTO`/`MEDIO`/`LONGO`/`ENFASE`). Não crie loops de `after` próprios para animar. Meça tempo de animação com `relogio(widget).agora`, não com `time.perf_counter`: ele não corre durante uma travada, então nada salta. Montagem pesada acontece coberta por uma `Neblina` e com tudo parado (`app.trocar_modo`). No `Carrossel`, cartões e linhas são peças (`peca`): mudar tamanho ou cor redesenha, mover é barato. Respeite "Reduzir movimento" (`movimento.reduzido(widget)`).
- **Ícones** são Phosphor: duotone nas compras, regular na interface. Os ids do catálogo continuam os ids antigos (Tabler) para não migrar o banco; o campo `phosphor` diz o desenho.
- **Cor da compra**: use sempre `acentos.viva(nome)`, da bolha à página inteira de uma compra, parcela ou assinatura (`limpar_tela(rota, cor)`; o menu acompanha), para a compra ter a mesma cor em toda tela. A paleta sai de OKLab em dois registros (pastéis claros, editoriais profundos) com claridade e croma nivelados: não ajuste uma cor isolada. Cadastro novo nasce com `acentos.sugerir`; texto por cima sai de `acentos.tinta(cor)`. A cor nunca vai sozinha: leva ícone, inicial ou nome.
- **Sobre a cor**: textos, linhas e botões saem de `material_ui.tintas(superficie)`, que garante contraste de 4,5 em toda a paleta. `texto()`, `Button` e `Scrollbar` já leem a superfície do pai; não fixe `TEXT`, `MUTED` ou `EDGE` em telas de detalhe.
- **Urgência**: a cor é da compra, então o atraso nunca depende dela. Listas seguem o vencimento, com as vencidas primeiro; o atraso vai no `Selo` (ponto e palavra em negrito, `editorial_ui`) e o termo é sempre "Vencida". Só o que pede ação agora tem botão `primary`; os outros usam `contornado=True`. Um elemento forte por linha: não some selo cheio, ícone escuro e botão.
- **Vencimento**: com cartão que tem dia (`cartoes.vencimento`), as parcelas em aberto vencem nele e `cartoes.alinhar` mantém isso a cada gravação; as pagas nunca mudam. Sem cartão, ou com cartão sem dia, vale a data da compra. Assinaturas têm o próprio dia de cobrança.
- **Sem modais**: formulário longo é `Folha`, ação curta é `Faixa`, informação abre no lugar (`app.informacoes`, com `ancora`), erro de validação aparece no próprio formulário (`app.erro`) e ação reversível acontece na hora, com "Desfazer" no aviso. Janela de confirmação (`messagebox.askyesno`) só para o que não tem volta: hoje, excluir cartão e mudar o dia de vencimento de um cartão com parcelas em aberto. Sair de uma edição não pergunta: avisa e oferece "Retomar".
- **Pagamento**: todo "Pagar" abre `app.formulario_pagamento(id)`, sem sair da tela, e termina no aviso com "Desfazer".
- **Cantos**: `material_ui.contorno` devolve arcos de verdade; não use `smooth=True` com ele.
- **Janela estreita**: o mínimo é 680 px. Colunas secundárias saem em `Lista.CORTES`; teste em 680, 940 e 1200.
- **Fontes**: leia `fonte.FAMILIA` (texto, Avenir Next no Mac) e `fonte.SERIFA` (títulos, Charter no Mac) na hora de desenhar. Não fixe nomes de fonte. Exceção: `logo.py` usa Georgia.
- **Cards** de linha só nas listas de compras parceladas e de assinaturas. O resto (Visão geral, tabela de parcelas, Seus cartões) fica como tabela com divisórias. Não espalhe cards sem pedido.
- Dinheiro em centavos; formatação via helpers de `modelo.py` (`dinheiro`, `moeda`).
- Mudanças visuais: inclua captura de antes/depois no PR quando possível.

## Dados do usuário: nunca toque

- O banco real fica em `~/Library/Application Support/Finanças pessoais/` no Mac, e a pasta `dados/` do clone no Mac é um link para lá (não existe no GitHub).
- Não leia, copie, migre, apague nem commite nada em `dados/`, `*.sqlite*`, `*.db` ou `backup*/` (já estão no `.gitignore`).
- Mudança de esquema no banco precisa ser compatível com bancos existentes e ser avisada no PR.

## Fluxo de trabalho

- Uma tarefa por branch, criada a partir da `main` atualizada. PR para `main`.
- Nunca trabalhe em paralelo na mesma branch que outro agente (Codex e Claude usam este repositório). Termine e faça merge de um PR antes de começar outro que toque os mesmos arquivos.
- Não faça push direto na `main` nem reescreva o histórico de branches alheias.
- Descrição do PR em português: o que mudou, por quê e quais testes rodaram.
- Depois do merge, o dono atualiza o Mac com `git pull` na pasta do repositório; o app do Dock carrega o código de lá.
