# tools/ — pipeline de dados (CA-09)

`build_dataset.py` transforma o CSV "Dados dos Radares" da ANTT em `radars.json` + `manifest.json`. Python 3, somente biblioteca padrao.

## Uso
```
python3 -I tools/build_dataset.py --input data/antt-radares-2026-10.csv \
  --out-dir data/out --version 2026.12.1 [--generated-at 2026-12-09T00:00:00Z]
python3 -I -m unittest discover -s tools/tests -v
```
`--generated-at` (ISO UTC `AAAA-MM-DDTHH:MM:SSZ`) e injetavel: mesma entrada + versao + generated_at => mesmo `radars.json` e mesmo sha256, byte a byte. Sem ele usa o horario atual.

## Regras
1. Leitura em ISO-8859-1, separador `;`, decimal com virgula.
2. Mantem so `situacao = Ativo`.
3. Descarta (e conta no stdout, nunca em silencio) linhas com coordenada ausente/invalida, fora da caixa do Brasil (lat -33.75..5.28, lon -73.99..-34.79) ou sentido desconhecido.
4. Remove duplicatas a menos de 30 m (haversine) no mesmo `direction`; guloso sobre ordem deterministica (rodovia, km, sentido, lat, lon). Pontos proximos em sentidos diferentes sao mantidos.
5. Ordenacao deterministica; `id` = primeiros 12 hex do SHA-256 de `lat|lon|type|direction|highway|km`.

## Tipos (`type`)
Valores reais do CSV 2026-10: `Controlador` (1028 linhas) e `Redutor` (226).

| ANTT | enum | observacao |
|---|---|---|
| Controlador | `speed_controller` | controlador eletronico de velocidade |
| Redutor | `speed_bump` | redutor eletronico de velocidade/lombada; a ANTT nao detalha mais — premissa, revisar se surgir dicionario oficial |
| (qualquer outro) | `other` | contado no relatorio |

O enum tambem reserva `fixed`, `section_start`, `section_end`, `traffic_light` (mapeados por regra para rotulos ainda nao vistos no CSV: "Fixo", "Radar fixo", "Inicio de trecho", "Fim de trecho", "Semaforo").

## Direcao e azimute (`bearing`)
A ANTT informa so `Crescente`, `Decrescente` ou `Crescente/Decrescente` (km). Grava-se `direction` = `increasing` | `decreasing` | `both` (o último vale para trechos fiscalizados nos dois sentidos). O `bearing` (graus 0-360, 0 = norte, sentido horario; 1 casa decimal) e **estimado** a partir da geometria da propria rodovia (slice S1b), nunca inventado:

1. Agrupa os radares por **(rodovia, uf, concessionaria, tipo_de_pista)** e ordena por km. Decisao: o campo `rodovia` nao e confiavel sozinho. No CSV ele vem como `BR-101`, mas tambem `092`, `151`, `182` (rodovias estaduais, sem prefixo — nao e truncamento do pipeline, ja e assim na ANTT), nomes como `Contorno de Florianopolis` / `Acesso BR-277`, e o mesmo `BR-101`, `BR-116`, `BR-153`, `BR-163` etc. aparece em ate 6 UFs, cada trecho com sua concessionaria e seu proprio marco zero de km. Misturar grupos geraria vizinhos de rodovias diferentes. `Marginal` x `Principal` tambem separa (pista paralela, mesmo km). `uf`, `concessionaria` e `tipo_de_pista` sao usados so internamente: `radars.json` nao ganha campos (formato e `id` inalterados).
2. Vizinhos = radares do mesmo grupo (qualquer sentido, inclusive `both`) com km anterior/posterior mais proximo e diferenca de km >= 0,2 (evita usar o radar do sentido oposto no mesmo km, cujo vetor seria ruido de coordenada).
3. Vizinho so vale se a diferenca de km e <= 8 km **e** a razao distancia_geodesica / diferenca_km esta entre 0,5 e 1,2 (km coerente com o chao).
4. Azimute do sentido de km crescente = vetor vizinho_anterior -> vizinho_posterior; com um so lado valido, radar -> vizinho. `decreasing` soma 180 graus. `both` ou sem vizinho valido => `null` (o app deve tratar `bearing` nulo).

Resultado no CSV 2026-10 (1.159 radares gravados): **730 com bearing estimado, 429 null** — 181 `both` (sem sentido unico, por regra), 201 sem vizinho valido a ate 8 km, 47 com razao geodesica incoerente (nenhum sem km). Dos 978 direcionais, 730 (74,6%) ganharam bearing. O stdout do script imprime essas contagens.

## Esquema do `radars.json`
Lista de `{id, lat, lon, type, direction, bearing, limit_light, limit_heavy, source, highway, km}`; `limit_*` em km/h (null se ausente); `source` = `antt`; `km` em quilometros (3 casas). JSON compacto UTF-8 com `\n` final.

## `manifest.json`
`{version, sha256 (do radars.json), generated_at, count, sources:[{name, license, url}]}`.

## Licenca e atribuicao
Fonte: ANTT — Dados dos Radares, licenca Creative Commons Attribution (CC BY). A atribuicao ("Dados: ANTT - Agencia Nacional de Transportes Terrestres, CC BY") deve aparecer na tela "Sobre" do app (CA-10). Dados abertos apenas; proibido usar bases proprietarias (ADR 0003).


## Radares do OpenStreetMap (`fetch_osm.py`, `osm_radars.py`)
```
python3 -I tools/fetch_osm.py --out osm.json [--states SP,RJ]
python3 -I tools/build_dataset.py --input antt.csv --osm osm.json --out-dir out --version 2026.12.1
```
`fetch_osm.py` consulta a Overpass API por estado (espelhos em ordem, com espera crescente) e falha se vierem menos de 5.000 radares no Brasil todo. Saida: nos de radar + vias que os contem (so as tags usadas).

Regras de `osm_radars.py`:
- Entram nos com `highway=speed_camera` ou `enforcement` em `maxspeed`, `speed_camera`, `traffic_signals`, `red_light_camera`, `average_speed`.
- Tipo: `red_light_camera`/`traffic_signals` sem `maxspeed` -> `traffic_light`; `traffic_calming=*` -> `speed_bump`; `average_speed` -> `other`; o resto -> `fixed`.
- `limit_light` = `maxspeed` do no (so numero, ex. `60`, `40kmh`); sem ele, o `maxspeed` da via se todas as vias do no concordam. `limit_heavy` = `maxspeed:hgv`.
- `bearing`: so se o no esta numa via de mao unica (`oneway=yes/-1`, rotatoria, motorway) ou em varias que concordam em 30 graus; `oneway=-1` inverte. Sem isso, usa a tag `direction` (graus, ponto cardeal, ou forward/backward numa via unica). Se nada serve, `null`.
- `direction` e sempre `both`; `km` e sempre `null`; `highway` e o primeiro `ref` da via.
- Dedup: OSM < 40 m de ANTT (sentido nao oposto) cai; OSM x OSM < 30 m cai, preferindo o que tem `bearing`; dois sentidos conhecidos com mais de 90 graus de diferenca nunca sao duplicata.
- `id` = `osm-<id do no>` (estavel entre execucoes).


## Radares do DER-SP e da CET-SP (`fetch_dersp.py`, `dersp_radars.py`, `fetch_cetsp.py`, `cetsp_radars.py`)
```
python3 -I tools/fetch_dersp.py --out dersp.xlsx
python3 -I tools/fetch_cetsp.py --out cetsp.csv
python3 -I tools/build_dataset.py --input antt.csv --dersp dersp.xlsx --cetsp cetsp.csv --osm osm.json --out-dir out --version 2026.12.3
```
Os `fetch_*` descobrem o recurso pela API CKAN, validam cabecalho e minimo de linhas e gravam `<arquivo>.sha256` (checksum, URL, data da fonte, licenca).

**CET-SP** (`cetsp-<hash>`, hash do `CODIGO LOCAL`; CSV UTF-8 com BOM, separador `,`):
- Ativo = `DESATIVACAO` vazia (879 de 2.074 linhas no CSV 2026-11).
- Tipo pelo `ENQUADRAMENTO`: contem `V` -> `fixed`; sem `V` e com `A`/`P` -> `traffic_light`; o resto (rodizio, fretado, faixa exclusiva sem velocidade) e descartado e contado (4 no CSV 2026-11). A coluna `TIPO` e sempre `FIXO`.
- Limite: `50 km/h` -> leve 50; `90/60 km/h` -> leve 90, pesado 60 (maior e menor; a CET nao define a ordem: premissa, ver `docs/FONTES.md`).
- `direction` sempre `both` e `bearing` nulo: o texto da CET so tem `(BAIRRO/CENTRO)` ou `(INTERLAGOS/CASTELO BRANCO)`, que nao e azimute sem geometria de via; nenhuma descricao traz ponto cardeal.

**DER-SP** (`dersp-<hash>` do `Codigo`; planilha lida com `zipfile`):
- Linhas sem codigo (115) sao descartadas; `Cancelamento` preenchido descarta; coordenada em `Coordenadas` ("lat, lon"); 3 linhas com longitude sem sinal/truncada caem em "fora do Brasil" e nao sao consertadas.
- Tipo: `C*` (CEV, CEC) -> `fixed`; `R*` (REV, REC) -> `speed_bump` (como a ANTT). Legenda das siglas nao publicada: [nao confirmado].
- `highway` = `Rodovia` como vem (`SP 008`), `km` = `Km`; sem limite de velocidade (`limit_*` nulos), `direction` `both`, `bearing` nulo (so um ponto cardeal em `Faixas` marca "um sentido", nunca vira azimute).

**Juncao** (`build_dataset.merge_official`, `merge_osm`; constantes no topo de `build_dataset.py`):

| par | raio | quem vence |
|---|---|---|
| DER-SP ou CET-SP x oficial de maior prioridade (ANTT > DER-SP) | 40 m | o de maior prioridade |
| mesma fonte oficial | 10 m | o primeiro (ordem por id) |
| OSM x ANTT, OSM x DER-SP | 40 m | o oficial |
| OSM x CET-SP | 25 m | a CET-SP |
| OSM x oficial de um unico sentido | 20 m | o oficial |

Sentidos opostos conhecidos (>90 graus) nunca sao duplicata. O oficial vencedor (DER-SP, CET-SP; nunca a ANTT) e completado pelo OSM so onde esta vazio: `limit_light` (e `limit_heavy`), `highway` e, somente se for de um unico sentido e o radar do OSM estiver a ate 20 m, `bearing`. "Um unico sentido": CET-SP = um unico par `(A/B)` e sem `OPOSTO` na descricao; DER-SP = `Faixas` com um unico ponto cardeal.


## Prefeituras com dados abertos (`fetch_pbh.py`, `fetch_recife.py`, `fetch_eptc.py`, `pbh_radars.py`, `recife_radars.py`, `eptc_radars.py`)
```
python3 -I tools/fetch_pbh.py --out pbh.csv        # BHTrans, CSV mensal (CC BY)
python3 -I tools/fetch_recife.py --out recife.csv  # CTTU, CSV (ODbL)
python3 -I tools/fetch_eptc.py --out eptc.dbf      # EPTC, .dbf do shapefile (uso livre com citacao da fonte)
python3 -I tools/build_dataset.py --input antt.csv --pbh pbh.csv --recife recife.csv --eptc eptc.dbf --out-dir out --version 2026.12.10
```
Cada `fetch_*` descobre o recurso (CKAN ou link publico), valida cabecalho e minimo de linhas e grava `<arquivo>.sha256` com fonte, data e licenca (o build le a data dai e a poe no manifesto). A BHTrans recusa (403) o User-Agent padrao; `fetch_util.py` manda um identificado.

- **BHTrans** (`pbh-<hash>`): so "Controlador Eletronico de Velocidade" (`fixed`) e "Detector de Avanco de Semaforo" (`traffic_light`); conversao proibida e invasao de faixa exclusiva sao descartados e contados (51 em 473). `GEOMETRIA` e `POINT (x y)` em EPSG:31983 (UTM 23S): `projection.py` reprojeta (serie de Kruger; testada contra a integral do arco de meridiano e por ida e volta). Limite fora de 5..130 (ha um 260, erro de digitacao na fonte) vira nulo. `SENTIDO_FISCALIZADO` "Unico" marca um sentido so (para herdar o sentido do OSM).
- **Recife** (`recife-<hash>`): so `FIXO` com velocidade; `40 km/h e 60 Km/h` -> leve 60, pesado 40 (mesma premissa da CET-SP). O CSV tem acentos corrompidos na origem; o endereco nao entra no `radars.json`. Datum nao declarado na fonte: tratado como WGS84.
- **Porto Alegre** (`eptc-<hash>`): le o `.dbf` (leitor dBase III minimo); "Fixo Controlador (Pardal)" -> `fixed`, "Fixo Redutor (Lombada)" -> `speed_bump`, "DAS" -> `traffic_light`; "Medidor Portatil (Radar)" (ponto de radar movel, 53 de 154) e descartado e contado.

## Campos por registro e arquivos por UF
`uf` (da fonte; no OSM, a UF da consulta ou a malha do IBGE via `uf_lookup.py`; fora de qualquer poligono = nulo), `confidence` (`high` oficial com limite; `medium` oficial sem limite ou OSM com limite; `low` OSM sem limite), `bearing_source`, `verified_at` e `valid_until`. Janelas (`VALIDITY_DAYS` em `build_dataset.py`): ANTT 120, DER-SP 180, CET-SP 200, BHTrans 60, Recife 400, EPTC 180, OSM 45 dias. `write_outputs` grava `radars.json`, `radars-<UF>.json` e o manifesto; `content_sha256` ignora `verified_at`/`valid_until`.

## Cobertura do OSM por UF (`osm_coverage.py`)
```
python3 -I tools/osm_coverage.py --pbf norte.osm.pbf --pbf sul.osm.pbf --out cobertura-osm.json --work /pasta/com/espaco
```
Precisa do `osmium` e dos extratos regionais do Geofabrik (nome comecando por `norte`, `nordeste`, `centro-oeste`, `sudeste` ou `sul`). Mede, por UF e classe de via, os km com `maxspeed` numerico, com valor implicito marcado e sem nada, e conta os nos de radar. Nao usa a Overpass (o servico publico bloqueou/derrubou a consulta em 10/12/2026).
