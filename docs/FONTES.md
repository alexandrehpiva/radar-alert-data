# Fontes de dados avaliadas

Consulta de 10/12/2026. Só entra na base fonte aberta com licença clara, coordenadas e dado confiável. Não se usa Radarbot, Waze, Google nem aplicativo proprietário (ADR 0003). `[não confirmado]` marca o que não foi possível verificar.

## Integradas

### CET-SP — Fiscalização Eletrônica, Locais Fiscalizados (`cetsp`)
- Portal: https://dados.prefeitura.sp.gov.br/dataset/fiscalizacao-eletronica-do-transito (API CKAN `package_show?id=fiscalizacao-eletronica-do-transito`).
- Licença: Creative Commons Atribuição (`cc-by`, campo `license_id` da API). Atualização semestral; conjunto modificado em 26/11/2026.
- Recurso usado: `fiscalizacao-eletronica-locais-fiscalizados-2026-11.csv` (modificado em 23/11/2026), guardado em `data/cetsp-locais-fiscalizados-2026-11.csv`, SHA-256 `ef8fd6253575ede6d1b2587079b24ca28d03a4f9c5daf39d99307f85dec8e32a` (também em `data/*.sha256`).
- Coordenadas: sim (`LATITUDE`, `LONGITUDE`). 2.074 linhas, 879 ativas (`DESATIVAÇÃO` vazia), todas de equipamento fixo. Limite em `VELOCIDADE`.
- Limitações: sem sentido estruturado (só `(BAIRRO/CENTRO)` no texto, sem ponto cardeal); uma linha pode reunir vários códigos (`5134/5452`); não lista fiscalização móvel; só a capital.
- Premissa [não confirmado]: em `90/60 km/h` e `60/50/50 km/h` o dicionário de dados da CET não diz a ordem; assumimos leve = maior valor e pesado = menor (bate com a Marginal, 90 km/h para carros e 60 km/h para caminhões). `REDUTOR` não é descrito no dicionário e não é usado.
- Dicionário da CET descreve `ENQUADRAMENTO`: V velocidade, A avanço de sinal, P parada sobre a faixa; R rodízio, F fretado, Z/VR caminhão, EXD/EXE faixa exclusiva, MT motocicleta, S trânsito seletivo, CPD/CPE conversão proibida.

### DER-SP — Radar (`dersp`)
- Portal: https://dadosabertos.sp.gov.br/dataset/radar (API CKAN `package_show?id=radar`), "Localização e informações relacionadas a radares instalados nas rodovias administradas pelo DER-SP".
- Licença: CC BY 4.0 (`CC-BY-4.0` na API). Conjunto atualizado em 13/08/2026 (planilha modificada em 05/08/2026).
- Arquivo: https://dersp.der.sp.gov.br/WebSite/Arquivos/DadosAbertos/AtivosRodoviarios/Radar/radares.xlsx, guardado em `data/dersp-radares-2026-08.xlsx`, SHA-256 `fdb44f57d11227dbc2355a44900171d728e6b5e9d6f35d17b1290cf83f177874`.
- Coordenadas: sim (`Coordenadas`, "lat, lon"). 1.291 linhas, 115 vazias, 1.176 radares, nenhum cancelado; 3 com longitude sem sinal ou truncada (descartadas, não corrigidas). Inclui rodovias de concessões estaduais (`Operadora`: Eixo SP, Via Paulista, EcoNoroeste, Entrevias, lotes do edital 145/2023 etc.).
- Traz rodovia, km, município, faixas por ponto cardeal e equipamento. Não traz limite de velocidade.
- [não confirmado] A legenda de `Tipo` (CEV, CEC, REV, REC) não é publicada nem na página do conjunto nem na da consulta; mapeamos `C*` -> `fixed` e `R*` -> `speed_bump`, como a ANTT trata "Redutor".
- [não confirmado] A atualização é irregular (sem frequência declarada): radares ativados depois de agosto/2026 podem faltar; notícias de 2026 falam em 634 radares em rodovias não concedidas, número que não foi reconciliado com a planilha.
- Página de consulta do DER (`PesquisaRadar.aspx`): não usada (a planilha traz os mesmos dados em formato aberto).

### OpenStreetMap (`osm`, já existente)
Snapshot `osm-br.json` com `timestamp_osm_base` 2026-12-10T06:01:35Z (Overpass por estado, feito pelo agente anterior). Consulta nova à Overpass para as Marginais, em 10/12/2026, falhou (HTTP 502 no servidor principal e resposta HTML de erro no espelho); por isso as contagens das Marginais usam o snapshot do dia. Licença ODbL 1.0.

## Rejeitadas ou sem confirmação

| Fonte | O que foi verificado | Decisão |
|---|---|---|
| ARTESP, dados abertos (https://dadosabertos.artesp.sp.gov.br), conjunto "Índice de Disponibilidade de Equipamentos" (CC BY) | CSV `disponibilidade-set-dez-2026.csv` (702 mil linhas), colunas `LOTE, CONCESSIONARIA, COD_EQUIPAMENTO, EQUIPAMENTO, DATA, HORA, EXCEDENTE, VALOR[%]`; é medição de disponibilidade, sem coordenadas | Rejeitada: sem localização |
| ARTESP, normas técnicas SUROD (PDF) sobre cadastro de radares e KMZ | Documentos internos de procedimento; busca no portal por "radar" e "fiscaliza" não achou lista de radares nem KMZ publicado | Não confirmado; rodovias concedidas estaduais já entram pela planilha do DER-SP |
| EMDEC / Prefeitura de Campinas | `dados.campinas.sp.gov.br` e `dadosabertos.campinas.sp.gov.br` não resolveram DNS desta máquina; busca web só achou notícias (144 a 154 pontos, 86 em semáforo e 68 de velocidade, números divergentes) e um site de multas que não é oficial | Não confirmado: sem lista aberta com coordenadas e licença. Em Campinas a base tem radares do DER-SP (rodovias) e do OSM (vias urbanas) |
| dados.gov.br | API pública responde 401 sem token; portal é aplicação web sem listagem acessível; busca web só trouxe os conjuntos da ANTT | Não confirmado: nenhum conjunto de radares municipais/estaduais além dos já usados foi encontrado |
| Prefeituras da Grande SP (Guarulhos, Osasco, Santo André, São Bernardo) | Busca não achou conjunto de dados abertos de radares | Não confirmado |
| Concessionárias (CCR, Ecovias, AutoBAn etc.) | Aparecem como `Operadora` na planilha do DER-SP; sites próprios não foram consultados | Coberto pelo DER-SP; sites próprios não verificados |
| Radarbot, Waze, Google, aplicativos | Proprietários | Fora de escopo por regra do projeto |

## Cobertura medida (base 2026.12.3, 10/12/2026)

| Região | 2026.12.2 (ANTT+OSM) | 2026.12.3 |
|---|---|---|
| Total | 10.454 | 11.647 (ANTT 1.159, DER-SP 1.110, CET-SP 865, OSM 8.513) |
| Capital SP (caixa lat -24,00..-23,35 / lon -46,83..-46,36) | 1.202 | 1.592 |
| Raio de 3 km da Faria Lima (-23,5845, -46,683) | 70 | 108 |
| Bandeirantes e Anhanguera (rodovia SP-348 e SP-330 pelo `ref`) | 44 | 75 |
| Marginal Pinheiros (faixa de 400 m em torno de linha aproximada) | 24 | 39 |
| Marginal Tietê (idem) | 43 | 58 |
| Campinas (caixa lat -23,10..-22,74 / lon -47,25..-46,95) | 99 | 119 |

Das 879 locais ativos da CET-SP, 210 não tinham radar a até 40 m na base 2026.12.2; na 2026.12.3 só 3 (rodízio, conversão proibida e trânsito seletivo, que não são velocidade nem sinal e foram descartados de propósito). Distância do radar CET-SP mais próximo do ponto -23,5845, -46,683: 92 m (código 5371, Rua Iguatemi, que não é a Faria Lima). Radar da CET-SP na própria Av. Faria Lima mais próximo: 660 m (5399, nº 2537, sentido Itaim/Pinheiros).

As linhas das Marginais e a caixa de Campinas são aproximações geográficas, não geometria oficial.
