# Licenças e atribuição dos dados

A base publicada (`radars.json`) reúne dados de quatro fontes. Quem a usa ou redistribui deve manter as atribuições abaixo; o `manifest.json` repete fonte, licença e atribuição em `sources`.

| Fonte | Licença | Atribuição |
|---|---|---|
| ANTT — Dados dos Radares | CC BY | Dados: ANTT, Agência Nacional de Transportes Terrestres. https://dados.antt.gov.br/dataset/radar |
| DER-SP — Radar | CC BY 4.0 | Dados: Departamento de Estradas de Rodagem do Estado de São Paulo (DER-SP). https://dadosabertos.sp.gov.br/dataset/radar |
| CET-SP — Fiscalização Eletrônica, Locais Fiscalizados | CC BY | Dados: Companhia de Engenharia de Tráfego (CET), Prefeitura de São Paulo. https://dados.prefeitura.sp.gov.br/dataset/fiscalizacao-eletronica-do-transito |
| OpenStreetMap | ODbL 1.0 | © colaboradores do OpenStreetMap. https://www.openstreetmap.org/copyright |

Os dados da CET-SP e do DER-SP foram transformados: seleção dos locais ativos, conversão de tipo e limite para o esquema do `radars.json`, remoção de duplicatas e preenchimento de limite, rodovia e sentido a partir do OpenStreetMap quando a fonte oficial não os traz. Os conjuntos originais são da CET-SP e do DER-SP; esta base não é publicada nem endossada por eles.

Como a base contém dados derivados do OpenStreetMap, o `radars.json` é uma base derivada sob a ODbL 1.0: mantenha a atribuição ao OpenStreetMap e a mesma licença para a base derivada. As licenças CC BY exigem atribuição e indicação de que houve modificação; a tela "Sobre" do aplicativo deve listar as quatro fontes.

A base não é uma fonte oficial de fiscalização.
