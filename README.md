# Eficiência de fundos com DEA-SBM

Versão pública de demonstração de um projeto privado de análise de fundos. Este repositório contém apenas código e dados sintéticos.

Dashboard em Python e Streamlit para comparar fundos de investimento em uma janela mensal. O núcleo resolve **um problema de programação linear por fundo** com SciPy/HiGHS. A saída mostra quais fundos estão na fronteira de eficiência da amostra e quais ajustes de insumos e de resultado aproximariam os demais dessa fronteira.

## Rode a demonstração

Com Python 3.12, a partir da raiz do projeto:

~~~bash
git clone https://github.com/im-alexandre/dashboard-dea-demo.git
cd dashboard-dea-demo
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run dashboard.py
~~~

Abra http://localhost:8501. A aplicação já inicia com **oito fundos fictícios**, sem baixar dados ou exigir credenciais. Na seção **DEA-SBM**, a abertura padrão mostra **4 fundos na fronteira e 4 fora dela**. Compare um fundo eficiente com um ineficiente, confira as folgas (*slacks*) e as metas (*targets*) e exporte o CSV. Mudar a janela ou os fundos selecionados muda o conjunto de referência e pode alterar os escores.

Opcionalmente, com Docker:

~~~bash
docker build -t dashboard-dea .
docker run --rm -p 127.0.0.1:8501:8501 dashboard-dea
~~~

## O que é otimizado

Cada fundo é uma unidade avaliada (DMU). Os **insumos** são patrimônio líquido médio, volatilidade anualizada e taxa média de administração. A **saída** é o fator de crescimento acumulado da cota, $1 + r$, na janela. O modelo trata o patrimônio como insumo por escolha metodológica; os resultados devem ser interpretados sob essa premissa.

Para um fundo com vetor de insumos $x_0$ e vetor de saídas $y_0$, o SBM não orientado minimiza:

$$
\rho = \frac{1-\frac1m\sum_i s^-_i/x_{0i}}{1+\frac1s\sum_r s^+_r/y_{0r}}
$$

Sujeito a $X\lambda+s^-=x_0$, $Y\lambda-s^+=y_0$, $\mathbf{1}^{\top}\lambda=1$ e variáveis não negativas. As folgas $s^-$ e $s^+$ indicam, respectivamente, excessos de insumo e déficits de saída. A soma unitária dos pesos impõe **retornos variáveis de escala (VRS)**.

O [núcleo SBM](dashboard_app/analytics/sbm.py) lineariza a razão por Charnes–Cooper: define $t$ como o inverso do denominador e multiplica os pesos e folgas por $t$. O código monta a função objetivo e as igualdades, chama `linprog(method="highs")` e divide as folgas resultantes por $t$ para recuperar suas unidades. A [camada de fundos](dashboard_app/analytics/dea.py) prepara os dados e transforma a solução em escores de 0 a 100, folgas, metas e classificação.

**Exemplo verificável:** se o fundo A tem metade de cada insumo do fundo B e apresenta fator de crescimento de 1,20 contra 1,00 de B, então A marca 100 e B marca aproximadamente **41,67**. O [teste de referência](tests/test_sbm.py) verifica esses valores, as folgas e as projeções.

## Dados próprios

Use a área de upload para trocar a demonstração por um ou mais CSVs com o mesmo esquema. Cabeçalhos alternativos são aceitos; as [regras de normalização](dashboard_app/constants.py) ficam no código.

| Coluna | Uso |
|---|---|
| `CNPJ_FUNDO_CLASSE` | Identificador do fundo; lido como texto |
| `DENOMINACAO_SOCIAL` | Nome exibido |
| `MES` ou `DT_COMPTC` | Mês de referência ou data da observação |
| `VL_QUOTA` | Valor positivo da cota |
| `VL_PATRIM_LIQ` ou `VL_PATRIM_MEDIO_MES` | Patrimônio, necessário para o DEA |
| `TAXA_ADM` | Taxa de administração, necessária para o DEA; prefira fração (`0.01` para 1%) |
| `VALOR_CDI_DIA` | Opcional; com data diária, retorna o CDI do mês por composição |

A volatilidade exige pelo menos dois retornos mensais válidos (três observações de cota). Insumos negativos, dados ausentes/inválidos e saída não positiva não entram no DEA. Insumos iguais a zero usam um piso numérico após a padronização de escala; reduções percentuais sobre zero ficam indefinidas. Falha do solver aparece como **Não calculado**. A taxa tem uma regra de compatibilidade legada para arquivos com mediana acima de 1,5; use frações de forma consistente para evitar ambiguidades.

O repositório não contém extratos reais. A demonstração é gerada no código, e o Docker não inclui CSVs locais.

## Estrutura e testes

- [`analytics/sbm.py`](dashboard_app/analytics/sbm.py): formulação matemática independente do Streamlit e do esquema dos fundos.
- [`analytics/dea.py`](dashboard_app/analytics/dea.py) e [`analytics/panel.py`](dashboard_app/analytics/panel.py): métricas, adaptação do modelo e interpretação dos resultados.
- [`ingestion.py`](dashboard_app/ingestion.py), [`demo.py`](dashboard_app/demo.py) e [`streamlit_service.py`](dashboard_app/streamlit_service.py): entrada, demonstração e interface.

~~~bash
python -m pip install -r requirements-dev.txt
python -m pytest
python -m ruff check .
python -m ruff format --check .
~~~

**Limites:** a fronteira é relativa à amostra e à janela analisadas; ela não prevê retorno nem constitui recomendação de investimento. A regressão e as correlações do painel são exploratórias e não fazem parte da otimização DEA.

Referência: Kaoru Tone (2001), [*A slacks-based measure of efficiency in data envelopment analysis*](https://doi.org/10.1016/S0377-2217%2899%2900407-5), *European Journal of Operational Research*, 130(3), 498–509.
