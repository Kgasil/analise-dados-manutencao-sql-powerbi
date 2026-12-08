# Power BI — roteiro reproduzível / Reproducible guide

Execute `python pipeline_manutencao.py`. Os arquivos em `saida/` são inteiramente sintéticos, gerados com semente fixa. Não representam nenhuma empresa.

## Modelo estrela

- ativos[codigo] (1) → ordens[codigo] (*)
- calendario[data] (1) → ordens[data] (*)
- Direção de filtro simples, das dimensões para a tabela fato.
- Power Query: importar os três CSVs UTF-8; data = Date, id e custo_centavos = Whole Number, horas = Decimal Number. Não somar IDs. Usar calendario[data] como tabela de datas.

## Medidas DAX (adaptar separadores conforme configuração regional)

```dax
Ordens = COUNTROWS(ordens)
Downtime h = SUM(ordens[horas])
Custo R$ = DIVIDE(SUM(ordens[custo_centavos]), 100)
Corretivas = CALCULATE([Ordens], ordens[tipo] = "Corretiva")
Pct Corretivas = DIVIDE([Corretivas], [Ordens])
MTTR proxy h = CALCULATE(AVERAGE(ordens[horas]), ordens[tipo] = "Corretiva")
```

O tempo de parada é proxy didática do reparo, não MTTR operacional medido. MTBF exige horas de operação; não calculado.

## Páginas sugeridas

1. Visão executiva: cartões de ordens, downtime, custo, % corretivas; tendência mensal e distribuição por linha.
2. Manutenção: Pareto de downtime por ativo, mix de manutenção e MTTR proxy por linha.
3. Qualidade: conciliação de registros brutos, válidos, duplicados e rejeitados via auditoria.json.

Verificar totais contra `auditoria.json` e `kpi_mensal.csv`. Não calcular a média de médias de MTTR; usar a medida no nível das ordens. Não existe PBIX publicado, e DAX ainda não foi executado no Power BI Desktop.

English: import the generated fact and dimensions, set types and one-to-many relationships, create the DAX measures, and reconcile results with the audit file. No real company data, PBIX or verified Power BI execution.
