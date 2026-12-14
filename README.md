# Dashboard antigo — Plotly + pandas

Versão em **HTML único** do dashboard de KPIs. Tudo (Plotly.js, CSS, fontes Geist e os dois temas) está embutido em `dashboard.html` — abre no navegador sem servidor e sem internet.

## Estrutura

```
dashboard-antigo/
├── dashboard.html   # dashboard Plotly, autocontido (dark por padrão)
├── back/
│   ├── dashboard.py     # simulação + KPIs + exportações
│   ├── requirements.txt # pandas, numpy, plotly
│   └── .venv/           # ambiente local (não versionar)
├── dados/
│   └── vendas.csv       # 36.388 pedidos simulados (24 meses)
├── fonts/               # Geist usada na geração do HTML
└── .gitignore
```

## Rodar

Requer Python 3.10+ (testado em 3.14):

```powershell
# da raiz do projeto
.\dashboard-antigo\back\.venv\Scripts\python.exe dashboard-antigo\back\dashboard.py
```

Para recriar o ambiente em outra máquina:

```powershell
python -m venv dashboard-antigo\back\.venv
.\dashboard-antigo\back\.venv\Scripts\pip install -r dashboard-antigo\back\requirements.txt
```

## O que o script faz

1. Gera a base simulada com `seed=42` (resultado reproduzível) e salva `dados/vendas.csv`;
2. Calcula os KPIs: receita, pedidos, ticket médio, margem bruta, variações, meta e séries mensal/diária;
3. Escreve `dashboard.html` nesta pasta, com paletas clara e escura e botão de alternância;
4. Também escreve `../dashboard-react/src/dados/kpis.json` com os agregados usados pela versão React.

> **Atenção:** embora o back esteja aqui, ele também alimenta o projeto React através do `kpis.json`. Se você separar em repositórios independentes, leve uma cópia do gerador junto ou versione o JSON gerado.

## Personalizar a simulação

Edite `gerar_dados()` em `back/dashboard.py`: `seed`, quantidade de meses, produtos, canais, regiões, descontos e sazonalidade. Depois rode o script para regerar os arquivos.
