# 💉🐾 Consulta com RAG ao guia de vacinação de cães e gatos da WSAVA

Perguntas em linguagem comum sobre vacinação de cães e gatos, respondidas apenas com base nas diretrizes da WSAVA 2024, com a página citada. Se a informação não está nos trechos encontrados, a resposta é "não encontrei".

## Exemplo

```
python search.py qual idade para vacinar contra a gripe em cães
```

> A idade de início para vacinar contra influenza canina, parainfluenza e *Bordetella* em cães é a seguinte:
>
> - Parainfluenza Canina (CPiV, VVM, parenteral): idade mínima de 6 semanas
> - Influenza Canina (H3N8, H3N2 ou bivalente): idade mínima de 6 semanas
> - *Bordetella bronchiseptica* de mucosa (intranasal ou oral): algumas a partir de 3 semanas, outras de 7 ou 8, conforme a bula
> - *Bordetella bronchiseptica* injetável (parenteral): o guia não informa a idade de início
>
> (p. 13)

## ⚙️ Como funciona

**Indexação (uma vez):**

1. O texto é extraído do PDF, página por página, e linhas repetidas de cabeçalho e rodapé são removidas. As tabelas são lidas à parte, um trecho por vacina, com o nome da coluna em cada dado (a da página 13 foi revisada à mão).
2. Cada página é dividida em trechos (*chunking*) de até 1.500 caracteres, com 2 linhas de *overlap*, guardando fonte e página como metadados.
3. Cada trecho vira um *embedding* (vetor de 1.024 dimensões) e é salvo no PostgreSQL com pgvector.

**Consulta (a cada pergunta):**

1. *Query rewriting*: o Gemini troca termos populares por termos técnicos ("gripe" vira influenza canina, parainfluenza etc.).
2. A pergunta reescrita vira um *embedding*.
3. O banco devolve os 15 trechos mais próximos (*top-k*), ignorando a bibliografia.
4. O Gemini responde usando só esses trechos.

Os pedidos à Voyage e ao Gemini têm *timeout* de 60 segundos e até 3 tentativas (*retry*), com espera crescente. A repetição vale para *timeout*, falha de rede e os erros 429 (limite atingido) e 503 (servidor sobrecarregado).

## Termos usados no Brasil

O guia é internacional e não usa vários nomes comuns aqui, como "gripe" ou "V10". A reescrita da pergunta traduz esses nomes para os termos do guia (influenza canina, cinomose, parvovírus etc.), senão a busca não encontra o trecho.

## 🛠️ Tecnologias

- Python
- PostgreSQL com pgvector, hospedado no Supabase
- Voyage AI (`voyage-4`) para os *embeddings*
- FastAPI e Uvicorn para o servidor do chat, com HTML, CSS e JavaScript na tela
- Gemini (`gemini-3.5-flash-lite`) para reescrever a pergunta e gerar a resposta
- `pypdf` para extrair o texto, `pdfplumber` para as tabelas, `psycopg` para acessar o banco e `requests` para as APIs

## 🚀 Como rodar

Requisitos: Python 3, um banco no Supabase e chaves da Voyage e do Gemini.

1. Crie o ambiente virtual e instale as dependências (comandos do PowerShell):

```
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install pypdf pdfplumber requests "psycopg[binary]" python-dotenv fastapi uvicorn
```

2. Baixe o [PDF das diretrizes](https://wsava.org/wp-content/uploads/2024/07/WSAVA-VC-Guidelines-2024-Portuguese.pdf) e salve na pasta `data/`.

3. Crie o arquivo `.env`:

```
VOYAGE_API_KEY=
DATABASE_URL=
GEMINI_API_KEY=
```

4. Crie a tabela no SQL Editor do Supabase:

```sql
create extension if not exists vector;
create table chunks (
  id bigserial primary key,
  text text not null,
  source text not null,
  page int not null,
  embedding vector(1024) not null
);
```

5. Indexe o guia. Leva cerca de 12 minutos, por causa do *rate limit* da conta gratuita da Voyage:

```
python extract.py
```

6. Abra o chat:

```
uvicorn app:app --reload
```

Depois acesse http://127.0.0.1:8000. Para perguntar direto pelo terminal:

```
python search.py qual idade para vacinar contra a gripe em cães
```

## 📚 O que aprendi

- Integrar APIs (Voyage e Gemini) e montar um *pipeline* de RAG do PDF até a resposta.
- Fazer busca vetorial com pgvector e SQL parametrizado.
- Controlar formato e limites da resposta pelo *system prompt*: citar a página, ter um *fallback* ("não encontrei") e perguntar a espécie quando ela muda a resposta.
- Enviar dados em lotes para respeitar o *rate limit*.
- Usar *retry* e *timeout* em chamadas a APIs, repetindo só os erros passageiros.

### 🔍 Investigando uma falha de busca

**Sintoma:** "qual idade para vacinar contra a gripe" respondia "não encontrei", embora o guia tenha essa informação.

**Investigação:** imprimi as páginas dos trechos recuperados, li o trecho direto no banco e conferi no PDF.

**Causas e correções:**

| Causa | Correção |
|---|---|
| O guia não usa a palavra "gripe" | *Query rewriting* |
| A bibliografia ocupava 3 das 10 posições | Filtro no SQL (`page < 36`) e *top-k* de 5 para 10 |
| A extração desmontou a tabela: um trecho misturava três vacinas e perdeu o título | Um trecho por vacina, com espécie e nome |

Também conferi contra a fonte um resumo da tabela gerado por IA e encontrei um erro na idade de início de uma vacina.

## 📊 Medição da busca

Em 12 perguntas com a página esperada anotada, a página certa veio entre os 5 primeiros trechos em todas (*recall@5* = 12/12). Para repetir:

```
python evaluate.py
```

## Limitações

- A medição da busca usa poucas perguntas, as mesmas que orientaram os ajustes, e confere só a página, não o trecho nem a resposta.
- Não substitui a avaliação de um médico-veterinário.

## 🔗 Fonte

Diretrizes de vacinação de cães e gatos da [WSAVA](https://wsava.org) (World Small Animal Veterinary Association), 2024. O conteúdo pertence aos autores; o PDF não está neste repositório.
