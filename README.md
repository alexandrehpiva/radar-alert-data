# Base de radares — Radar Alert

Base aberta de radares e pontos de fiscalização de velocidade, usada pelo aplicativo Radar Alert para avisar o motorista. Une os radares das rodovias federais concedidas (ANTT), das rodovias estaduais (DER-SP), da capital paulista (CET-SP), de Belo Horizonte (BHTrans), do Recife (CTTU), de Porto Alegre (EPTC) e os pontos mapeados no OpenStreetMap, que completam o restante do país. Cobertura por UF, lacunas e plano de manutenção: [`docs/COBERTURA.md`](docs/COBERTURA.md). Uma rotina semanal baixa as fontes, gera a base e publica uma nova versão nas [Releases](../../releases) quando algo mudou.

## Como o aplicativo usa

Em **Ajustes > URL de atualização**, o aplicativo recebe:

```
https://github.com/alexandrehpiva/radar-alert-data/releases/latest/download/manifest.json
```

Ele compara a versão do `manifest.json`, baixa o `radars.json` só se mudou, confere o SHA-256 e a contagem, e troca a base de forma atômica. Se a rede falhar ou o hash não bater, a base anterior continua valendo.

## Arquivos publicados

- `manifest.json`: versão, SHA-256 do `radars.json`, data de geração, contagem e fontes (com licença, atribuição, data da fonte e janela de validade em dias). Campos aditivos para quem lê por UF: `content_sha256` (hash do conteúdo sem as datas de verificação), `unassigned_uf` e `ufs` (por UF: arquivo, contagem, `sha256` dos bytes e `content_sha256`).
- `radars.json`: contrato do app 0.7.0, lista de radares com `id`, `lat`, `lon`, `type`, `direction`, `bearing`, `limit_light`, `limit_heavy`, `source` (`antt`, `dersp`, `cetsp`, `pbh`, `recife`, `eptc` ou `osm`), `highway` e `km`. Campos **aditivos** (o app ignora chaves que não conhece): `uf`, `confidence` (`high`, `medium`, `low`), `bearing_source` (`antt_neighbors`, `osm_oneway`, `osm_tag`, `osm_inherited` ou nulo), `verified_at` (dia da geração em que a linha foi vista na fonte) e `valid_until` (`verified_at` mais a janela da fonte).
- `radars-<UF>.json` (27 arquivos no máximo, só as UFs com radar): os mesmos registros, filtrados por UF. Quem lê por UF compara o `content_sha256` do manifesto e só baixa o arquivo da UF que mudou. Os radares do DER-SP e da CET-SP têm `id` `dersp-<hash>` e `cetsp-<hash>` (hash estável do código do equipamento na fonte), `direction` sempre `both`, `bearing` nulo (herdado do OpenStreetMap só quando o ponto é de um único sentido e há radar mapeado a até 20 m) e, no DER-SP, `limit_*` nulos (a planilha não traz limite). Os radares do OpenStreetMap têm `id` no formato `osm-<id do nó>`, `direction` sempre `both` e `km` nulo; o `bearing` vem do sentido da via de mão única em que o radar está e fica nulo quando não há evidência.

## Como a base é gerada

1. `tools/fetch_antt.py` descobre pela API CKAN o CSV mais recente de "Dados dos Radares" e confere o cabeçalho.
2. `tools/build_dataset.py` mantém só radares ativos, converte vírgula decimal e codificação, valida coordenadas no Brasil, remove duplicatas a menos de 30 m no mesmo sentido e estima o azimute do sentido fiscalizado pelos vizinhos da mesma rodovia (nunca inventa: sem vizinho coerente, fica nulo).
3. `tools/fetch_osm.py` consulta a Overpass API do OpenStreetMap, estado por estado, e traz os nós `highway=speed_camera` e `enforcement=*` com as vias que os contêm. `tools/osm_radars.py` converte esses nós: tipo (`fixed`, `traffic_light`, `speed_bump`), limite a partir de `maxspeed` (ou da via, quando o nó não tem), rodovia pelo `ref` da via e sentido pela via de mão única. O radar do OpenStreetMap a menos de 40 m de um da ANTT é descartado (a ANTT prevalece), assim como duplicatas a menos de 30 m; pistas opostas não contam como duplicata.
4. `tools/fetch_dersp.py` baixa a planilha `Radar` do DER-SP e `tools/fetch_cetsp.py` o CSV mais recente de "Locais Fiscalizados" da CET-SP (ambos descobertos pela API CKAN; gravam um `.sha256` com checksum, URL e data da fonte). `tools/dersp_radars.py` e `tools/cetsp_radars.py` os convertem (tipo, limite, rodovia/km; ver `tools/README.md`). Prioridade na junção: ANTT > DER-SP > CET-SP > prefeituras (BHTrans, CTTU, EPTC; cidades distintas) > OpenStreetMap. Um radar de fonte oficial a menos de 40 m de outro de maior prioridade é descartado; na mesma fonte, a menos de 10 m. O radar do OpenStreetMap a menos de 40 m de um DER-SP (25 m de um CET-SP; 20 m de um oficial de um único sentido) é descartado e só completa o que faltar (limite, rodovia, sentido).
5. Prefeituras com dados abertos: `tools/fetch_pbh.py` (BHTrans, CSV mensal; coordenadas em UTM 23S reprojetadas por `tools/projection.py`), `tools/fetch_recife.py` (CTTU, CSV) e `tools/fetch_eptc.py` (EPTC, `.dbf` do shapefile). Cada conversor descarta e **conta** o que não é velocidade nem sinal (detector de conversão proibida, radar portátil etc.).
6. Cada registro recebe a `uf` (da fonte; no OpenStreetMap, da consulta por estado ou da malha do IBGE baixada para `data/ibge-malha-uf.geojson` por `tools/fetch_ibge.py`), `confidence`, `bearing_source` e as datas de validade; o build grava um arquivo por UF e o manifesto.
7. `tools/should_publish.py` só libera a publicação se o **conteúdo** mudou (`content_sha256`) e não parece quebrado (menos de 1.000 radares ou queda maior que 20% abortam a execução). Conteúdo igual com a última publicação de mais de 30 dias também publica, para renovar `verified_at`/`valid_until`.

Para rodar localmente (Python 3, sem dependências):

```
python3 -I -m unittest discover -s tools/tests
python3 -I tools/fetch_antt.py --out antt.csv
python3 -I tools/fetch_dersp.py --out dersp.xlsx
python3 -I tools/fetch_cetsp.py --out cetsp.csv
python3 -I tools/fetch_osm.py --out osm.json
python3 -I tools/fetch_pbh.py --out pbh.csv
python3 -I tools/fetch_recife.py --out recife.csv
python3 -I tools/fetch_eptc.py --out eptc.dbf
python3 -I tools/build_dataset.py --input antt.csv --dersp dersp.xlsx --cetsp cetsp.csv --pbh pbh.csv --recife recife.csv --eptc eptc.dbf --osm osm.json --out-dir out --version 2026.12.10
```

**Convenção da versão (`--version`):** `ano.mês.dia`, sem zero à esquerda (`2026.12.10`; para o dia 9, `2026.12.9`, nunca `2026.12.09`). O aplicativo compara a versão por partes numéricas e só troca a base quando a nova é maior que a atual; um zero à esquerda não muda o valor, mas misturar formatos ou datar de trás para frente faz uma base antiga vencer a nova.

**As bases não são versionadas neste repositório.** Nem as fontes baixadas nem os arquivos gerados entram no git: `data/` e `out/` estão no `.gitignore`, e a base pronta (`radars.json`, `radars-<UF>.json`, `manifest.json`) é gerada pelo workflow semanal e publicada só nas [Releases](https://github.com/alexandrehpiva/radar-alert-data/releases). A cada execução o workflow baixa as fontes frescas (ANTT, DER-SP, CET-SP, BHTrans, Recife, EPTC, OpenStreetMap e a malha estadual do IBGE) com os `tools/fetch_*.py`. Para rodar localmente, baixe as fontes para `data/` (cada `fetch_*.py` grava também `*.sha256` com origem e data); sem elas, os testes que usam instantâneos reais (e os que dependem da malha do IBGE, `python3 tools/fetch_ibge.py`) são pulados, não falham. Os testes sem dados reais usam fixtures pequenas em `tools/tests/fixtures/`. Detalhes das fontes avaliadas e rejeitadas em [`docs/FONTES.md`](docs/FONTES.md); licenças em [`docs/LICENCAS.md`](docs/LICENCAS.md).

## Fontes e licenças dos dados

**Dados dos Radares** — Agência Nacional de Transportes Terrestres (ANTT), licença Creative Commons Atribuição (CC BY): https://dados.antt.gov.br/dataset/radar. Cobre somente rodovias federais concedidas; as concessionárias enviam os dados, então a qualidade varia.

**Fiscalização Eletrônica — Locais Fiscalizados** — Companhia de Engenharia de Tráfego (CET), Prefeitura de São Paulo, licença Creative Commons Atribuição (CC BY): https://dados.prefeitura.sp.gov.br/dataset/fiscalizacao-eletronica-do-transito. Cobre só a capital paulista; atualização semestral. Dados: CET-SP / Prefeitura de São Paulo, CC BY.

**Radar** — Departamento de Estradas de Rodagem do Estado de São Paulo (DER-SP), licença Creative Commons Atribuição 4.0 (CC BY 4.0): https://dadosabertos.sp.gov.br/dataset/radar. Cobre as rodovias estaduais; sem limite de velocidade na planilha. Dados: DER-SP, CC BY 4.0.

**Fiscalização Eletrônica** — BHTrans / Prefeitura de Belo Horizonte, CC BY: https://dados.pbh.gov.br/dataset/fiscalizacao-eletronica. **Equipamentos de Monitoramento e Fiscalização de Trânsito** — CTTU / Prefeitura do Recife, ODbL: https://dados.recife.pe.gov.br/dataset/equipamentos-de-monitoramento-e-fiscalizacao-de-transito. **Localização de Equipamentos de Fiscalização** — EPTC / Prefeitura de Porto Alegre, dados abertos de uso livre com citação da fonte: https://prefeitura.poa.br/eptc/projetos/observamob (termo em [`docs/LICENCAS.md`](docs/LICENCAS.md)).

**OpenStreetMap** — © colaboradores do OpenStreetMap, disponível sob a [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/): https://www.openstreetmap.org/copyright. Os radares do OpenStreetMap são mapeados por voluntários: podem faltar pontos, haver pontos desatualizados e o limite de velocidade é o mapeado, não o da sinalização oficial.

Como esta base contém dados derivados do OpenStreetMap, o `radars.json` publicado é uma base derivada sob a ODbL 1.0: quem a redistribuir deve manter a atribuição ao OpenStreetMap e a mesma licença para a base derivada.

A base não é uma fonte oficial de fiscalização.
