# Fontes de dados avaliadas

Consulta de 10/12/2026. Só entra na base fonte aberta com licença clara, coordenadas e dado confiável. Não se usa Radarbot, Waze, Google nem aplicativo proprietário (ADR 0003). `[não confirmado]` marca o que não foi possível verificar.

## Integradas

### CET-SP — Fiscalização Eletrônica, Locais Fiscalizados (`cetsp`)
- Portal: https://dados.prefeitura.sp.gov.br/dataset/fiscalizacao-eletronica-do-transito (API CKAN `package_show?id=fiscalizacao-eletronica-do-transito`).
- Licença: Creative Commons Atribuição (`cc-by`, campo `license_id` da API). Atualização semestral; conjunto modificado em 26/11/2026.
- Recurso usado: `fiscalizacao-eletronica-locais-fiscalizados-2026-11.csv` (modificado em 23/11/2026), baixado para `data/cetsp-locais-fiscalizados-2026-11.csv`, SHA-256 `ef8fd6253575ede6d1b2587079b24ca28d03a4f9c5daf39d99307f85dec8e32a` (também em `data/*.sha256`, gerado ao baixar; `data/` não é versionado, a fonte é baixada de novo a cada execução).
- Coordenadas: sim (`LATITUDE`, `LONGITUDE`). 2.074 linhas, 879 ativas (`DESATIVAÇÃO` vazia), todas de equipamento fixo. Limite em `VELOCIDADE`.
- Limitações: sem sentido estruturado (só `(BAIRRO/CENTRO)` no texto, sem ponto cardeal); uma linha pode reunir vários códigos (`5134/5452`); não lista fiscalização móvel; só a capital.
- Premissa [não confirmado]: em `90/60 km/h` e `60/50/50 km/h` o dicionário de dados da CET não diz a ordem; assumimos leve = maior valor e pesado = menor (bate com a Marginal, 90 km/h para carros e 60 km/h para caminhões). `REDUTOR` não é descrito no dicionário e não é usado.
- Dicionário da CET descreve `ENQUADRAMENTO`: V velocidade, A avanço de sinal, P parada sobre a faixa; R rodízio, F fretado, Z/VR caminhão, EXD/EXE faixa exclusiva, MT motocicleta, S trânsito seletivo, CPD/CPE conversão proibida.

### DER-SP — Radar (`dersp`)
- Portal: https://dadosabertos.sp.gov.br/dataset/radar (API CKAN `package_show?id=radar`), "Localização e informações relacionadas a radares instalados nas rodovias administradas pelo DER-SP".
- Licença: CC BY 4.0 (`CC-BY-4.0` na API). Conjunto atualizado em 13/08/2026 (planilha modificada em 05/08/2026).
- Arquivo: https://dersp.der.sp.gov.br/WebSite/Arquivos/DadosAbertos/AtivosRodoviarios/Radar/radares.xlsx, baixado para `data/dersp-radares-2026-08.xlsx`, SHA-256 `fdb44f57d11227dbc2355a44900171d728e6b5e9d6f35d17b1290cf83f177874`.
- Coordenadas: sim (`Coordenadas`, "lat, lon"). 1.291 linhas, 115 vazias, 1.176 radares, nenhum cancelado; 3 com longitude sem sinal ou truncada (descartadas, não corrigidas). Inclui rodovias de concessões estaduais (`Operadora`: Eixo SP, Via Paulista, EcoNoroeste, Entrevias, lotes do edital 145/2023 etc.).
- Traz rodovia, km, município, faixas por ponto cardeal e equipamento. Não traz limite de velocidade.
- [não confirmado] A legenda de `Tipo` (CEV, CEC, REV, REC) não é publicada nem na página do conjunto nem na da consulta; mapeamos `C*` -> `fixed` e `R*` -> `speed_bump`, como a ANTT trata "Redutor".
- [não confirmado] A atualização é irregular (sem frequência declarada): radares ativados depois de agosto/2026 podem faltar; notícias de 2026 falam em 634 radares em rodovias não concedidas, número que não foi reconciliado com a planilha.
- Página de consulta do DER (`PesquisaRadar.aspx`): não usada (a planilha traz os mesmos dados em formato aberto).

### BHTrans — Fiscalização Eletrônica, Belo Horizonte (`pbh`)
- Portal: https://dados.pbh.gov.br/dataset/fiscalizacao-eletronica (API CKAN `https://ckan.pbh.gov.br/api/3/action/package_show?id=fiscalizacao-eletronica`). Licença: Creative Commons Atribuição (`cc-by`). Periodicidade mensal declarada; 54 recursos CSV (um por mês, 2022-06 a 2026-11).
- Recurso usado: `20261103_fiscalizacao_eletronica.csv` (modificado em 15/11/2026), baixado para `data/pbh-fiscalizacao-eletronica-2026-11.csv`. O servidor responde 403 ao User-Agent padrão do curl; com um User-Agent identificado responde 200.
- 473 linhas: 214 controladores eletrônicos de velocidade, 208 detectores de avanço de semáforo, 28 de conversão/retorno proibido e 23 de invasão de faixa exclusiva (MOVE). Entram os 422 de velocidade e semáforo; 126 são descartados como duplicata a menos de 10 m (várias faixas no mesmo ponto), restando 296 radares.
- Coordenadas em `POINT (x y)`, metros, SIRGAS 2000 / UTM 23S (EPSG:31983, dito na página do conjunto); reprojetadas em `tools/projection.py`. Os 422 pontos caem dentro de Belo Horizonte (teste com o arquivo real). SIRGAS 2000 tratado como WGS84 (diferença menor que 1 m).
- Limitações: sem sentido em azimute (texto com par de vias/bairros), sem situação nem data de instalação, um valor de limite claramente errado (260, vira nulo).

### CTTU — Equipamentos de Monitoramento e Fiscalização de Trânsito, Recife (`recife`)
- Portal: https://dados.recife.pe.gov.br/dataset/equipamentos-de-monitoramento-e-fiscalizacao-de-transito. Licença: ODbL (`odc-odbl`). Criado em 27/02/2026, modificado em 02/03/2026; frequência anual.
- Recurso: "Lista de Equipamentos de fiscalização de trânsito" (CSV, `;`), baixado para `data/recife-equipamentos-fiscalizacao-2026-03.csv`. O link do arquivo redireciona para um armazenamento com URL assinada de 1 hora; o da API CKAN é estável.
- 87 linhas, todas `FIXO` com velocidade (40 a 60 km/h), `latitude`/`longitude` em graus; 79 radares depois de remover 8 duplicatas a menos de 10 m. O CSV tem acentos corrompidos na origem (não afeta o que usamos).
- Premissa [não confirmado]: datum não declarado, tratado como WGS84. O dicionário cita `MÓVEL`, que o CSV não traz. Há um segundo CSV ("Monitoramento CTTU", 51 linhas, sem tipo nem limite) que não foi usado.

### EPTC — Localização de Equipamentos de Fiscalização, Porto Alegre (`eptc`)
- Página: https://prefeitura.poa.br/eptc/projetos/observamob (ObservaMOB). Termo de uso na própria página: "Os dados são abertos, de uso livre, é permitida a reprodução, distribuição e adaptação, desde que citada a fonte: Empresa Pública de Transporte e Circulação – EPTC". **Não há licença nomeada** (CC etc.): o termo é a base de uso; ver `docs/LICENCAS.md`.
- Arquivo: compartilhamento público https://drive.procempa.com.br/s/eNwpddbxXW7fN6B/download (zip com `Dados espaciais/_MEV_20261204.zip`, shapefile; atualizado em 04/12/2026). Usamos só o `.dbf` (atributos `LATITUD`/`LONGITU` em texto decimal), baixado para `data/eptc-equipamentos-fiscalizacao-2026-12.dbf`. O link do compartilhamento pode mudar: o `fetch_eptc.py` falha em vez de gravar lixo.
- 154 linhas, todas "Ativo": 53 medidores portáteis (ponto de radar móvel, descartados), 46 pardais, 40 lombadas eletrônicas e 15 dispositivos de avanço de sinal (DAS). 101 radares gravados, 100 depois da duplicata.

### Malha de UF do IBGE (apoio, não é fonte de radar)
- API de malhas do IBGE, UFs, qualidade intermediária (https://servicodados.ibge.gov.br/api/v3/malhas/paises/BR?intrarregiao=UF&qualidade=intermediaria&formato=application/vnd.geo+json), baixada para `data/ibge-malha-uf.geojson`. Serve só para achar a UF de um radar quando a fonte não a diz (OSM). Malha simplificada: divisas com erro de alguns quilômetros. Licença da malha [não confirmado].

### OpenStreetMap (`osm`, já existente)
Snapshot `osm-br.json` com `timestamp_osm_base` 2026-12-10T06:01:35Z (Overpass por estado, coleta própria). Consulta nova à Overpass para as Marginais, em 10/12/2026, falhou (HTTP 502 no servidor principal e resposta HTML de erro no espelho); por isso as contagens das Marginais usam o snapshot do dia. Licença ODbL 1.0.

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
| DNIT, "Localização de radares" (https://servicos.dnit.gov.br/multas/informacoes/equipamentos-fiscalizacao) | Página carregada por JavaScript, sem arquivo para baixar achado; o site gov.br/dnit declara CC BY-ND 3.0 (ND proíbe obra derivada); a página de dados abertos do DNIT não lista conjunto de radares | Não utilizável / não confirmado |
| PRF, dados abertos | Só acidentes (BAT) e multas, sem conjunto de radares | Sem fonte |
| Seinfra-BA, lista de radares (PDF de 15/09/2026, 79 radares com latitude/longitude) | Tem coordenadas, mas é PDF e não declara licença | Não utilizável sem licença; candidata se o governo da Bahia publicar em formato aberto |
| DER-MG, localização de radares fixos e portáteis | Tabela HTML sem latitude/longitude; atualizada em 09/12/2026 | Sem coordenadas (poderia ser geocodificada por rodovia e km: plano) |
| IPEM-ES (medidores.xml, `cc-by`) e IPEM-RJ (CSV semestral, `odc-pddl`) | Registros de aferição de radares, sem coordenadas (ES traz "ES-165 km 119" em texto livre) | Licença boa, dado sem localização |
| DER-RJ "fluxo de veículos e autuação 2024" (`odc-pddl`) | Só rodovia, km e nº de equipamentos | Sem coordenadas |
| DER-PR (PDF de radares do BPRv), CRBM/RS (radar móvel em PDF), Goinfra/GO (PDF, coordenadas "referenciais") | PDFs de inventário ou de radar móvel, sem licença declarada | Não utilizável |
| Mogi das Cruzes/SP (https://dados.mogidascruzes.sp.gov.br/dataset/dados_sobre_radar, 39 pontos com lat/lon) | `license_id` vazio ("Nenhuma Licença Fornecida"); última atualização em 2024 | Não utilizável sem licença |
| Rio de Janeiro (CET-Rio), Curitiba (Setran), Brasília (Detran-DF, GeoServer `Detran:equipamentos_eletronico`), Fortaleza (AMC) | Páginas fora do ar ou bloqueadas (503/403/timeout) na consulta; o WFS do Detran-DF deu ECONNRESET | Não confirmado: tentar de novo (DF e Rio são as mais promissoras) |
| Salvador, Goiânia, Manaus, Belém, São Luís, Natal, João Pessoa, Maceió, Aracaju, Teresina, Campo Grande, Cuiabá, Florianópolis, Vitória, Palmas, Porto Velho, Rio Branco, Boa Vista, Macapá e demais capitais; Niterói, Uberlândia, Londrina, Joinville, Ribeirão Preto, Sorocaba, Santos, São José dos Campos | Busca por dados abertos de radares não achou conjunto; portais não abertos um a um | Não confirmado (ausência não provada) |

A pesquisa das fontes novas (federal, estadual e municipal) foi feita em 10/12/2026 por consulta às páginas e APIs públicas dos portais; as amostras de BHTrans, Recife e EPTC foram baixadas de novo diretamente e conferidas contra o que os conversores esperam. O servidor principal da Overpass (`overpass-api.de`) passou a responder "permanently banned" para este computador e os espelhos testados devolveram erro de banco; por isso a coleta nova do OSM não pôde ser refeita nesta data e a cobertura do OSM usa o snapshot `osm-br.json` de 10/12/2026 e extratos do Geofabrik (ver `docs/COBERTURA.md`).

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
