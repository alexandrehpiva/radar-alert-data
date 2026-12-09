# Base de radares — Radar Alert

Base aberta de radares de rodovias federais concedidas, usada pelo aplicativo Radar Alert para avisar o motorista. Uma rotina semanal baixa o arquivo mais recente da ANTT, gera a base e publica uma nova versão nas [Releases](../../releases) quando algo mudou.

## Como o aplicativo usa

Em **Ajustes > URL de atualização**, o aplicativo recebe:

```
https://github.com/alexandrehpiva/radar-alert-data/releases/latest/download/manifest.json
```

Ele compara a versão do `manifest.json`, baixa o `radars.json` só se mudou, confere o SHA-256 e a contagem, e troca a base de forma atômica. Se a rede falhar ou o hash não bater, a base anterior continua valendo.

## Arquivos publicados

- `manifest.json`: versão, SHA-256 do `radars.json`, data de geração, contagem e fontes.
- `radars.json`: lista de radares com `id`, `lat`, `lon`, `type`, `direction`, `bearing`, `limit_light`, `limit_heavy`, `source`, `highway` e `km`.

## Como a base é gerada

1. `tools/fetch_antt.py` descobre pela API CKAN o CSV mais recente de "Dados dos Radares" e confere o cabeçalho.
2. `tools/build_dataset.py` mantém só radares ativos, converte vírgula decimal e codificação, valida coordenadas no Brasil, remove duplicatas a menos de 30 m no mesmo sentido e estima o azimute do sentido fiscalizado pelos vizinhos da mesma rodovia (nunca inventa: sem vizinho coerente, fica nulo).
3. `tools/should_publish.py` só libera a publicação se a base mudou e não parece quebrada (menos de 1.000 radares ou queda maior que 20% abortam a execução).

Para rodar localmente (Python 3, sem dependências):

```
python3 -I -m unittest discover -s tools/tests
python3 -I tools/fetch_antt.py --out antt.csv
python3 -I tools/build_dataset.py --input antt.csv --out-dir out --version 2026.12.09
```

`data/antt-radares-2026-10.csv` é um instantâneo usado só como material dos testes.

## Fonte e licença dos dados

Dados dos Radares — Agência Nacional de Transportes Terrestres (ANTT), licença Creative Commons Atribuição (CC BY): https://dados.antt.gov.br/dataset/radar

A base cobre somente rodovias federais concedidas; as concessionárias enviam os dados, então a qualidade varia. Não é uma fonte oficial de fiscalização.
