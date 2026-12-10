# Licenças e atribuição dos dados

A base publicada (`radars.json`) reúne dados de sete fontes. Quem a usa ou redistribui deve manter as atribuições abaixo; o `manifest.json` repete fonte, licença e atribuição em `sources`.

| Fonte | Licença | Atribuição |
|---|---|---|
| ANTT — Dados dos Radares | CC BY | Dados: ANTT, Agência Nacional de Transportes Terrestres. https://dados.antt.gov.br/dataset/radar |
| DER-SP — Radar | CC BY 4.0 | Dados: Departamento de Estradas de Rodagem do Estado de São Paulo (DER-SP). https://dadosabertos.sp.gov.br/dataset/radar |
| CET-SP — Fiscalização Eletrônica, Locais Fiscalizados | CC BY | Dados: Companhia de Engenharia de Tráfego (CET), Prefeitura de São Paulo. https://dados.prefeitura.sp.gov.br/dataset/fiscalizacao-eletronica-do-transito |
| BHTrans — Fiscalização Eletrônica (Belo Horizonte) | CC BY (`cc-by` na API CKAN) | Dados: Prefeitura de Belo Horizonte / BHTrans. https://dados.pbh.gov.br/dataset/fiscalizacao-eletronica |
| CTTU — Equipamentos de Monitoramento e Fiscalização de Trânsito (Recife) | ODbL 1.0 (`odc-odbl` na API CKAN) | Dados: Prefeitura do Recife / CTTU. https://dados.recife.pe.gov.br/dataset/equipamentos-de-monitoramento-e-fiscalizacao-de-transito |
| EPTC — Localização de Equipamentos de Fiscalização (Porto Alegre, ObservaMOB) | "dados abertos, de uso livre, permitida a reprodução, distribuição e adaptação, desde que citada a fonte" (termo da página, sem licença nomeada) | Dados: Empresa Pública de Transporte e Circulação (EPTC), Prefeitura de Porto Alegre. https://prefeitura.poa.br/eptc/projetos/observamob |
| OpenStreetMap | ODbL 1.0 | © colaboradores do OpenStreetMap. https://www.openstreetmap.org/copyright |

Os dados da CET-SP e do DER-SP foram transformados: seleção dos locais ativos, conversão de tipo e limite para o esquema do `radars.json`, remoção de duplicatas e preenchimento de limite, rodovia e sentido a partir do OpenStreetMap quando a fonte oficial não os traz. Os conjuntos originais são da CET-SP e do DER-SP; esta base não é publicada nem endossada por eles.

Como a base contém dados derivados do OpenStreetMap, o `radars.json` é uma base derivada sob a ODbL 1.0: mantenha a atribuição ao OpenStreetMap e a mesma licença para a base derivada. As licenças CC BY exigem atribuição e indicação de que houve modificação; a tela "Sobre" do aplicativo deve listar as sete fontes.

**Atenção, EPTC:** a licença do conjunto de Porto Alegre é o termo escrito na página do ObservaMOB, não uma licença padrão (CC etc.). O termo autoriza reprodução, distribuição e adaptação com citação da fonte, que é o que esta base faz; se o mantenedor preferir só licença nomeada, basta retirar `--eptc` do job (nada mais depende dela). O recorte de UF usa a malha estadual do IBGE (baixada para `data/ibge-malha-uf.geojson`, não versionado), só para achar a UF de um ponto; o IBGE publica as malhas como dados abertos, mas o texto exato da licença da malha **não foi confirmado** nesta consulta.

A base não é uma fonte oficial de fiscalização.
