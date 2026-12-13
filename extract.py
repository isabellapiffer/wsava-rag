import json
import os
import time

import pdfplumber
import psycopg
import requests
from dotenv import load_dotenv
from pypdf import PdfReader

from read_tables import PDF, TABLE_PAGES, table_blocks, text_outside_tables
from tables import TABLE_BLOCKS

load_dotenv()

reader = PdfReader(PDF)
text = [page.extract_text() for page in reader.pages]

# nas páginas com tabela, fica só o texto de fora dela
with pdfplumber.open(PDF) as pdf:
    for number in TABLE_PAGES + [13]:
        text[number - 1] = text_outside_tables(pdf.pages[number - 1])


def clean_page(page_text):
    lines = []
    for line in page_text.split('\n'):
        line = line.strip()

        if (
            not line.startswith(('Journal of Small Animal Practice', '17485827'))
            and line != 'Proprietary'
        ):
            lines.append(line)
    return '\n'.join(lines)


pages = [clean_page(page_text) for page_text in text]

MAX_SIZE = 1500
OVERLAP = 2


def chunk_page(page_text):
    parts = []
    lines = []
    for line in page_text.split('\n'):
        if lines and len('\n'.join(lines + [line])) > MAX_SIZE:
            parts.append('\n'.join(lines))
            lines = lines[-OVERLAP:]
        lines.append(line)
    parts.append('\n'.join(lines))
    return parts


chunks = []
for number, page_text in enumerate(pages, start=1):
    for part in chunk_page(page_text):
        if not part.strip():
            continue
        chunks.append({'text': part, 'source': 'Diretrizes de vacinação WSAVA 2024', 'page': number})

for block in table_blocks() + TABLE_BLOCKS:
    chunks.append({'text': block['text'], 'source': 'Diretrizes de vacinação WSAVA 2024', 'page': block['page']})

print(len(chunks))

BATCH_SIZE = 20

with psycopg.connect(os.environ['DATABASE_URL'], autocommit=True) as db:
    db.execute('delete from chunks')
    for start in range(0, len(chunks), BATCH_SIZE):
        batch = chunks[start:start + BATCH_SIZE]
        response = requests.post(
            'https://api.voyageai.com/v1/embeddings',
            headers={'Authorization': f"Bearer {os.environ['VOYAGE_API_KEY']}"},
            json={'model': 'voyage-4', 'input': [chunk['text'] for chunk in batch], 'input_type': 'document'},
            timeout=60,
        )
        if not response.ok:
            raise RuntimeError(response.text)
        for chunk, item in zip(batch, response.json()['data']):
            db.execute(
                'insert into chunks (text, source, page, embedding) values (%s, %s, %s, %s::vector)',
                [chunk['text'], chunk['source'], chunk['page'], json.dumps(item['embedding'])],
            )
        print(f'gravados: {start + len(batch)} de {len(chunks)}')
        time.sleep(61)
    print(db.execute('select count(*) from chunks').fetchone()[0])
