import json
import os
import sys
import time

import psycopg
import requests
from dotenv import load_dotenv

load_dotenv()


def post_with_retry(url, headers, body):
    for attempt in range(1, 4):
        try:
            response = requests.post(url, headers=headers, json=body, timeout=60)
            if response.status_code not in (429, 503) or attempt == 3:
                break
        except (requests.Timeout, requests.ConnectionError):
            if attempt == 3:
                raise
        print(f"tentativa {attempt} falhou, tentando de novo")
        time.sleep(2 * attempt)
    if not response.ok:
        raise RuntimeError(response.text)
    return response.json()


def ask_gemini(instruction, text):
    data = post_with_retry(
        "https://generativelanguage.googleapis.com/v1beta/interactions",
        {"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
        {
            "model": "gemini-3.5-flash-lite",
            "system_instruction": instruction,
            "input": text,
            "generation_config": {"thinking_level": "low"},
        },
    )
    output = next(step for step in data["steps"] if step["type"] == "model_output")
    return output["content"][0]["text"]


rewrite_instruction = """Reescreva a pergunta para buscar em uma diretriz de vacinação de cães e gatos.
Troque termos populares por termos técnicos.
Gripe em cães: influenza canina, parainfluenza, Bordetella (tosse dos canis).
Gripe em gatos, gripe felina ou rinotraqueíte: herpesvírus felino e calicivírus felino.
Polivalente, múltipla, V8 ou V10 (cães): cinomose, adenovírus, parvovírus, parainfluenza e leptospirose.
Polivalente, múltipla ou V3 (gatos): panleucopenia felina, herpesvírus felino e calicivírus felino.
V4 (gatos): as da V3 e Chlamydia felis (clamídia).
Clamídia ou clamidia (gatos): Chlamydia felis.
V5 (gatos): as da V4 e FeLV (vírus da leucemia felina).
O guia não usa esses nomes: na pergunta reescrita, troque-os pela lista completa de doenças, sem escrever V3, V4, V5, V8, V10, polivalente ou múltipla.
Mude apenas os termos populares e mantenha as outras palavras da pergunta.
Se a pergunta atual depender da anterior (por exemplo, sobre o mesmo animal ou doença), complete-a. Se for outro assunto, ignore a anterior.
Não mude o tipo da pergunta: pergunta de sim ou não continua de sim ou não. "Não pode ... outras vacinas?" pergunta se o animal pode receber outras vacinas.
Responda só com a pergunta reescrita."""

instruction = """Você responde perguntas sobre vacinação de cães e gatos.
Use apenas os trechos fornecidos.
Responda direto na primeira frase. Quando a pergunta for sobre idade, doses, intervalo ou revacinação e houver mais de uma vacina, liste uma por linha, com a idade de início, o número de doses, o intervalo e a revacinação.
Liste todas as vacinas relacionadas à pergunta. Se faltar um dado em uma dessas listas, escreva "o guia não informa".
Escreva em linguagem simples e fácil de ler.
Se usar uma sigla, coloque o significado entre parênteses.
Coloque as páginas usadas só no final, assim: (p. 4) ou (p. 4, 12). Não coloque páginas no meio do texto.
Se a resposta não estiver nos trechos, diga "não encontrei".
Quando a resposta for não, diga também o que os trechos recomendam no lugar.
Se a resposta mudar conforme a espécie e a pergunta não disser se é cão ou gato, apenas pergunte qual é a espécie."""

def rewrite(question, previous=""):
    return ask_gemini(rewrite_instruction, f"Pergunta anterior: {previous}\nPergunta atual: {question}")


def retrieve(search_question):
    embedding = post_with_retry(
        "https://api.voyageai.com/v1/embeddings",
        {"Authorization": f"Bearer {os.environ['VOYAGE_API_KEY']}"},
        {"model": "voyage-4", "input": [search_question], "input_type": "query"},
    )["data"][0]["embedding"]

    # a p. 22 traz as tabelas de abrigo, que têm outro protocolo
    skipped_page = 0 if "abrigo" in search_question.lower() else 22

    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        rows = db.execute(
            "select page, text from chunks where page < 36 and page <> %s order by embedding <=> %s::vector limit 15",
            [skipped_page, json.dumps(embedding)],
        ).fetchall()
    return rows


def ask(question, previous=""):
    start = time.time()
    search_question = rewrite(question, previous)
    print(search_question)
    print(f"reescrita: {time.time() - start:.1f}s")

    start = time.time()

    rows = retrieve(search_question)
    print([page for page, text in rows])
    print(f"embedding e busca: {time.time() - start:.1f}s")

    start = time.time()

    context = "\n\n".join(f"[página {page}]\n{text}" for page, text in rows)
    answer = ask_gemini(instruction, f"Trechos:\n{context}\n\nPergunta: {question}\nPergunta completa: {search_question}")
    print(f"resposta: {time.time() - start:.1f}s")
    return answer, search_question


if __name__ == "__main__":
    print(ask(" ".join(sys.argv[1:]))[0])
