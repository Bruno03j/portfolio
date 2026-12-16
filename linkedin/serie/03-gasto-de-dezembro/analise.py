# Ep. 3: quanto do empenho anual do Executivo federal sai em dezembro.
# Fonte: Raio-X da Administração Pública Federal (SEGES/MGI), arquivo orcamento.csv de cada mês.
# Os valores do arquivo são acumulados no ano até o mês de referência.
# Uso: python analise.py <pasta com raiox-AAAA-MM.zip>
import zipfile, csv, io, sys, json, os
from collections import defaultdict
P = sys.argv[1]
GRUPOS = {'4': 'Investimentos', '3': 'Outras despesas correntes', '1': 'Pessoal e encargos'}
def num(s):
    s = (s or '').strip()
    return float(s) if s else 0.0
def ler(mes):
    z = zipfile.ZipFile(f'{P}/raiox-{mes}.zip')
    t = defaultdict(lambda: [0.0, 0.0])
    with z.open('orcamento.csv') as f:
        for r in csv.DictReader(io.TextIOWrapper(f, encoding='latin-1')):
            if 'FINANC' in r['nome_resultado_primario'].upper():
                continue
            g = r['codigo_grupo_natureza_despesa']
            if g in GRUPOS:
                t[g][0] += num(r['valor_despesas_empenhadas'])
                t[g][1] += num(r['valor_despesas_liquidadas'])
    return t
linhas = []
for nome in sorted(os.listdir(P)):
    if not nome.startswith('raiox-'):
        continue
    mes = nome[6:13]
    if not mes.startswith(('2020', '2021', '2022', '2023', '2025')):
        continue
    t = ler(mes)
    for g, (e, l) in t.items():
        linhas.append({'ano': int(mes[:4]), 'mes': int(mes[5:]), 'grupo': GRUPOS[g], 'empenhado_acum': round(e, 2), 'liquidado_acum': round(l, 2)})
    print(mes, flush=True)
with open('linhas.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=list(linhas[0]))
    w.writeheader(); w.writerows(linhas)
idx = {(r['ano'], r['mes'], r['grupo']): r for r in linhas}
res = {}
for g in GRUPOS.values():
    for a in (2020, 2021, 2022, 2023, 2025):
        n, d = idx[(a, 11, g)], idx[(a, 12, g)]
        dez = d['empenhado_acum'] - n['empenhado_acum']
        res[f'{g}|{a}'] = {
            'empenhado_ano_bi': round(d['empenhado_acum'] / 1e9, 2),
            'empenhado_dez_bi': round(dez / 1e9, 2),
            'parte_dez': round(dez / d['empenhado_acum'], 4),
            'vezes_mes_medio_jan_nov': round(dez / (n['empenhado_acum'] / 11), 2),
            'nao_liquidado_no_ano': round(1 - d['liquidado_acum'] / d['empenhado_acum'], 4),
        }
json.dump(res, open('resultados.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
for k, v in res.items():
    print(k, v)
