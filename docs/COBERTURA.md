# Cobertura da base de radares e de limites, por UF

Objetivo: motorista em qualquer lugar do Brasil, uso pessoal; base de radares e de limites por UF, com atualização automática barata e fonte e validade por registro. Nada aqui é específico de uma cidade: a UF e a região são parâmetro dos geradores.

Dados medidos em 10/12/2026. Radares: base `2026.12.11` gerada de ANTT (CSV 2026-10), DER-SP (2026-08), CET-SP (2026-11), BHTrans (2026-11), Recife (2026-03), EPTC (2026-12) e OpenStreetMap (snapshot Overpass de 10/12/2026 06:01 UTC, UF pela malha do IBGE). Vias: extratos do Geofabrik (norte, nordeste, centro-oeste e sul de 10/12; sudeste de 09/12). Os números vêm de `tools/coverage_report.py` e `tools/osm_coverage.py` (saída em `data/cobertura-osm-2026-12-10.json`, local e não versionada).

## 1. Radares por fonte e UF (base publicada, depois de remover duplicatas)

| UF | ANTT | DER-SP | CET-SP | Prefeituras | OSM | Total |
|---|---:|---:|---:|---:|---:|---:|
| AC | 0 | 0 | 0 | 0 | 0 | 0 |
| AL | 0 | 0 | 0 | 0 | 41 | 41 |
| AM | 0 | 0 | 0 | 0 | 11 | 11 |
| AP | 0 | 0 | 0 | 0 | 0 | 0 |
| BA | 1 | 0 | 0 | 0 | 320 | 321 |
| CE | 0 | 0 | 0 | 0 | 502 | 502 |
| DF | 2 | 0 | 0 | 0 | 270 | 272 |
| ES | 93 | 0 | 0 | 0 | 132 | 225 |
| GO | 118 | 0 | 0 | 0 | 323 | 441 |
| MA | 0 | 0 | 0 | 0 | 110 | 110 |
| MG | 188 | 0 | 0 | 296 | 1118 | 1602 |
| MS | 52 | 0 | 0 | 0 | 85 | 137 |
| MT | 77 | 0 | 0 | 0 | 110 | 187 |
| PA | 21 | 0 | 0 | 0 | 70 | 91 |
| PB | 0 | 0 | 0 | 0 | 119 | 119 |
| PE | 0 | 0 | 0 | 79 | 249 | 328 |
| PI | 0 | 0 | 0 | 0 | 39 | 39 |
| PR | 214 | 0 | 0 | 0 | 870 | 1084 |
| RJ | 124 | 0 | 0 | 0 | 707 | 831 |
| RN | 0 | 0 | 0 | 0 | 73 | 73 |
| RO | 0 | 0 | 0 | 0 | 15 | 15 |
| RR | 0 | 0 | 0 | 0 | 21 | 21 |
| RS | 20 | 0 | 0 | 100 | 548 | 668 |
| SC | 166 | 0 | 0 | 0 | 488 | 654 |
| SE | 0 | 0 | 0 | 0 | 108 | 108 |
| SP | 71 | 1110 | 865 | 0 | 2023 | 4069 |
| TO | 12 | 0 | 0 | 0 | 30 | 42 |
| sem UF | 0 | 0 | 0 | 0 | 42 | 42 |
| **Brasil** | **1159** | **1110** | **865** | **475** | **8424** | **12033** |

Leitura: 12.033 radares (eram 11.647; BH, Recife e Porto Alegre somam 475 e o OSM perdeu os que cobriam os mesmos pontos). **AC e AP não têm nenhum radar na base**; AM, RO, RR, PI, AL e TO têm menos de 45. As UFs de dado oficial são as de rodovia federal concedida (ANTT), SP (DER-SP e CET-SP) e as três capitais novas; o resto é OpenStreetMap, mapeado por voluntários, sem garantia de completude nem de atualidade. Radar móvel e de fiscalização temporária não entram (não há ponto fixo para avisar). Ainda não dá para dizer quantos radares reais faltam: não há fonte de verdade aberta por UF para comparar.

## 2. Limite de velocidade no OSM: % de via com `maxspeed` numérico, por classe

| UF | km de via* | OSM nos de radar | % com maxspeed (todas) | motorway | trunk | primary | secondary | tertiary | unclassified | residential |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AC | 15904 | 0 | 7.4 | - | 98.2 | 18.1 | 63.3 | 20.3 | 0.4 | 3.0 |
| AL | 42524 | 41 | 4.3 | - | 87.1 | 27.2 | 6.6 | 1.7 | 0.0 | 0.7 |
| AM | 26876 | 11 | 10.8 | - | 80.0 | 74.1 | 18.1 | 2.7 | 1.1 | 5.5 |
| AP | 7557 | 0 | 1.1 | - | 0.0 | 5.6 | 1.7 | 2.4 | 0.1 | 1.3 |
| BA | 366077 | 330 | 4.7 | 93.2 | 75.5 | 41.8 | 15.1 | 7.8 | 0.8 | 0.9 |
| CE | 143362 | 562 | 4.4 | - | 68.4 | 34.0 | 18.4 | 6.7 | 0.4 | 1.3 |
| DF | 15407 | 275 | 18.5 | 89.3 | 89.1 | 87.9 | 69.4 | 19.2 | 0.4 | 2.0 |
| ES | 66680 | 165 | 14.8 | 87.6 | 95.7 | 38.4 | 25.8 | 13.3 | 12.4 | 7.8 |
| GO | 193299 | 338 | 7.5 | 77.8 | 54.8 | 32.1 | 19.5 | 8.8 | 3.3 | 4.1 |
| MA | 132475 | 111 | 4.3 | 99.7 | 71.1 | 40.2 | 14.7 | 3.3 | 0.5 | 1.2 |
| MG | 494042 | 1278 | 7.7 | 88.7 | 71.2 | 52.6 | 23.3 | 9.5 | 1.9 | 6.8 |
| MS | 102890 | 96 | 8.9 | 0.0 | 65.9 | 40.5 | 28.3 | 6.5 | 5.3 | 1.6 |
| MT | 200242 | 125 | 10.5 | 95.3 | 95.7 | 48.3 | 19.3 | 8.4 | 6.9 | 7.3 |
| PA | 151692 | 71 | 5.5 | - | 69.5 | 44.3 | 15.1 | 4.8 | 2.1 | 2.9 |
| PB | 79424 | 119 | 6.7 | - | 91.7 | 32.1 | 17.2 | 11.1 | 1.8 | 10.5 |
| PE | 126790 | 275 | 3.4 | - | 47.4 | 30.6 | 11.0 | 3.8 | 0.4 | 2.2 |
| PI | 102032 | 42 | 6.1 | - | 39.2 | 21.3 | 19.8 | 7.0 | 3.9 | 2.1 |
| PR | 247818 | 985 | 10.3 | 86.5 | 71.3 | 51.1 | 35.4 | 15.7 | 4.7 | 6.6 |
| RJ | 82772 | 789 | 11.7 | 88.9 | 91.3 | 68.5 | 34.1 | 14.9 | 1.6 | 3.3 |
| RN | 52224 | 73 | 3.8 | - | 47.6 | 18.2 | 5.7 | 6.5 | 0.9 | 2.0 |
| RO | 54902 | 15 | 8.0 | - | 98.2 | 55.5 | 29.1 | 7.0 | 1.5 | 10.6 |
| RR | 16982 | 21 | 8.9 | - | 97.3 | 49.1 | 33.3 | 6.9 | 0.1 | 2.5 |
| RS | 229047 | 599 | 10.8 | 94.1 | 64.1 | 46.5 | 29.8 | 23.0 | 3.9 | 4.4 |
| SC | 120489 | 579 | 11.1 | 91.8 | 80.9 | 64.6 | 35.4 | 15.3 | 2.0 | 7.6 |
| SE | 32158 | 113 | 3.1 | - | 84.3 | 17.3 | 14.0 | 1.7 | 0.0 | 1.8 |
| SP | 363956 | 2997 | 14.7 | 82.5 | 63.7 | 57.2 | 36.2 | 22.5 | 5.8 | 5.7 |
| TO | 81405 | 33 | 7.5 | - | 75.6 | 27.2 | 28.0 | 11.7 | 2.8 | 2.6 |

\* km de via das classes motorway, trunk, primary, secondary, tertiary, unclassified e residential (inclui os `_link`); `maxspeed` numérico em qualquer sentido (`maxspeed`, `maxspeed:forward` ou `maxspeed:backward`). A UF de uma via vem do primeiro ponto dela (malha do IBGE simplificada: vias de divisa podem trocar de UF). "-" = a UF não tem via dessa classe; "n/d" = sem medição. `OSM nos de radar` conta nós `highway=speed_camera` ou `enforcement=maxspeed|speed_camera|traffic_signals|red_light_camera|average_speed` no extrato (inclui semáforo; a base descarta duplicatas e o que cai perto de fonte oficial).

Leitura: nas rodovias principais (`trunk`) o OSM tem limite em 39% a 98% dos km conforme a UF, exceto o AP (0%); `motorway` quase só existe em SP, RJ, MG, BA, DF e poucas outras (MS aparece com 0%); em primárias vai de 5,6% (AP) a 88% (DF), em secundárias de 1,7% (AP) a 69% (DF), e em ruas locais e coletoras quase nunca passa de 10% (residencial: 0,7% a 10,6%). Por isso o pacote de limites (`map-server`, formato RASP) completa o que falta com o limite **presumido pelo CTB** (art. 61 §1º), marcado como tal por trecho (fonte `3`): em SP 86,3% da via tem limite presumido, em DF 83,1%, no AC 92,1% (pacotes gerados em 10/12/2026). O contrato do pacote manda o app tratar a fonte `3` como "limite presumido".

## 3. Lacunas por UF e fontes abertas novas possíveis

| UF | Fontes que entram hoje | Lacuna e fonte nova possível |
|---|---|---|
| AC | só OSM (0 radares) | Nenhuma lista aberta achada. Candidatas: pedido LAI ao DEMUTRAN/Detran-AC; mapear no OSM |
| AL | só OSM (41) | Nenhuma lista aberta achada |
| AM | só OSM (11); ANTT 0 | Manaus sem dado aberto achado; Detran-AM/IMMU por LAI |
| AP | nenhum radar (0) | Nenhuma fonte achada; OSM vazio |
| BA | ANTT 1 + OSM | Seinfra-BA publica PDF com 79 radares e lat/lon (15/09/2026), sem licença declarada: pedir autorização de uso ou LAI; Salvador sem dado aberto achado |
| CE | só OSM (502) | Fortaleza (AMC) não abriu; DER-CE/Detran-CE por LAI |
| DF | ANTT 2 + OSM | Detran-DF tem GeoServer (`Detran:equipamentos_eletronico`) que não respondeu; repetir a consulta (licença a confirmar) |
| ES | ANTT 93 + OSM | IPEM-ES (`cc-by`, aferição, sem coordenadas); DER-ES sem lista aberta achada |
| GO | ANTT 118 + OSM | Goinfra publica PDF (coordenadas "referenciais", sem licença); Goiânia sem dado aberto achado |
| MA | só OSM (110) | Nenhuma lista aberta achada |
| MG | ANTT 188 + BH 296 + OSM | DER-MG publica tabela HTML sem coordenadas (geocodificar por rodovia e km: plano); só BH tem coordenadas abertas |
| MS | ANTT 52 + OSM | Campo Grande/Agesul sem dado aberto achado |
| MT | ANTT 77 + OSM | Cuiabá/Sinfra sem dado aberto achado |
| PA | ANTT 21 + OSM | Belém sem dado aberto achado |
| PB | só OSM (119) | Nenhuma lista aberta achada |
| PE | Recife 79 + OSM | Só a capital tem lista aberta (ODbL, atualização anual); DER-PE só em portarias |
| PI | só OSM (39) | Nenhuma lista aberta achada |
| PR | ANTT 214 + OSM | DER-PR só publica inventário de radar portátil (sem local); Curitiba (Setran) não abriu |
| RJ | ANTT 124 + OSM | IPEM-RJ (`odc-pddl`) e DER-RJ sem coordenadas; CET-Rio fora do ar na consulta |
| RN | só OSM (73) | Nenhuma lista aberta achada |
| RO | só OSM (15) | Nenhuma lista aberta achada |
| RR | só OSM (21) | Nenhuma lista aberta achada |
| RS | ANTT 20 + POA 100 + OSM | Porto Alegre (EPTC) entra; DAER/Brigada só em PDF de radar móvel |
| SC | ANTT 166 + OSM | DEINFRA/SC sem lista aberta achada |
| SE | só OSM (108) | Nenhuma lista aberta achada |
| SP | ANTT 71 + DER-SP 1.110 + CET-SP 865 + OSM | Campinas (EMDEC) e Grande SP sem lista aberta; ARTESP sem coordenadas; a base ainda é a mais densa do país |
| TO | ANTT 12 + OSM | Palmas sem dado aberto achado |

Fontes avaliadas e rejeitadas, com licença e motivo: `docs/FONTES.md`. O que impede a maioria: dado só em PDF ou HTML, sem coordenadas ou sem licença declarada. Rotas realistas para as UFs sem nada: (1) pedido pela Lei de Acesso à Informação ao órgão de trânsito (pede a lista em formato aberto e a licença); (2) mutirão de mapeamento no OpenStreetMap (a ODbL já está na base); (3) geocodificar rodovia e km (DER-MG, IPEM-ES) com a geometria das rodovias do OSM, o que cria dado derivado e exige conferência.

## 4. Campos por registro (para o app saber quanto confiar)

`source` (fonte), `uf`, `confidence` (`high` oficial com limite, `medium` oficial sem limite ou OSM com limite, `low` OSM sem limite), `bearing_source` (`antt_neighbors`, `osm_oneway`, `osm_tag`, `osm_inherited`; nulo quando o rumo é nulo), `verified_at` (dia da geração em que a linha foi vista na fonte) e `valid_until` (`verified_at` mais a janela da fonte: ANTT 120 dias, DER-SP 180, CET-SP 200, BHTrans 60, Recife 400, EPTC 180, OSM 45). Tudo aditivo: o app 0.7.0 lê `radars.json` com `ignoreUnknownKeys` (conferido no código `RadarDatasetParser.kt`; não testado em aparelho). O `manifest.json` ganhou `content_sha256`, `ufs` (arquivo, contagem e hashes por UF) e, por fonte, `date` e `valid_days`.

Tamanho: `radars.json` passou de 2,2 MB para 3,6 MB (271 KB comprimido com gzip) por causa dos campos novos. Cada UF tem seu `radars-<UF>.json` (SP 1,2 MB; AC não tem arquivo, por não ter radar).

## 5. Plano de manutenção

| O quê | Como | Frequência | Custo | Estado |
|---|---|---|---|---|
| Base de radares | GitHub Actions (`.github/workflows/update-radars.yml`): baixa as 7 fontes, gera, publica só se o conteúdo mudou ou se a última publicação tem mais de 30 dias (renova `verified_at`/`valid_until`); aborta se a base encolher mais de 20% | semanal (segunda 06:17 UTC) | grátis (minutos de runner) | automático |
| Falha de uma fonte | o job falha e a base anterior continua valendo no app; nada é publicado pela metade | a cada execução | — | automático; plano: guardar o último arquivo bom de cada fonte municipal para a semana não ser perdida |
| Overpass (OSM) | `fetch_osm.py` por estado com 3 espelhos. Em 10/12/2026 o servidor principal respondeu "permanently banned" a uma coleta local e os espelhos devolveram erro de banco; o runner do GitHub pode ter outro resultado, **não testado** | semanal | — | risco aberto; se a coleta falhar, o job para sem publicar e a base anterior continua valendo; alternativa: trocar a coleta por extrato do Geofabrik + `osmium` (as peças já existem em `osm_coverage.py`) |
| Cobertura (tabelas acima) | `osm_coverage.py` nos 5 extratos do Geofabrik (~2,2 GB de download, ~9 min em um notebook, pico ~2,3 GB de RAM) + `coverage_report.py` | mensal, manual | disco temporário (alguns GB) | manual |
| Limites de velocidade por UF | `map-server/tools/speed_refresh.py` (launchd mensal): extrato regional, gera o pacote RASP por UF, confere hash, só troca se íntegro; SP leva ~6 min e 36,5 MB | mensal | CPU local | automático (exemplo de plist no `map-server`) |
| Fontes novas | reavaliar `docs/FONTES.md` (DF, Rio, Curitiba, Fortaleza e as UFs sem fonte): abrir o portal, conferir licença e coordenadas | trimestral | tempo | manual |

**Frescor por fonte (janela de validade):** a ANTT troca o nome do CSV a cada mês (descoberto pela API CKAN); a CET-SP atualiza por semestre; o DER-SP não declara frequência; a BHTrans publica um CSV por mês; Recife anual; a EPTC sem frequência declarada; o OSM muda todos os dias.

**Só em plano (não implementado):** fonte do Radarbot/Waze/Google é proibida; radar móvel (Porto Alegre lista 53 pontos de medidor portátil, descartados porque o enum do app não tem tipo "móvel"); limite por tipo de veículo e regra de horário (CET-SP tem velocidade variável por faixa horária: não está na fonte aberta em forma estruturada); arquivo por UF no app (o app 0.7.0 lê só `radars.json`); delta de download pelo `content_sha256` (a base já publica o hash; falta o cliente); fonte de verdade para medir quantos radares reais faltam.
