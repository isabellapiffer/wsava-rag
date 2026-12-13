import pdfplumber

PDF = "data/WSAVA-VC-Guidelines-2024-Portuguese.pdf"
# a p. 13 fica de fora: já tem blocos revisados à mão no tables.py
TABLE_PAGES = [12, 14, 17, 18, 19, 22]


def clean(text):
    return " ".join((text or "").split())


def without_shading(page):
    # ignora o sombreado de cada linha de texto, que partia as células
    return page.filter(lambda o: o["object_type"] != "rect" or o["height"] > 12)


def text_outside_tables(page):
    boxes = [table.bbox for table in without_shading(page).find_tables()]

    def outside(obj):
        if obj["object_type"] != "char":
            return True
        x = (obj["x0"] + obj["x1"]) / 2
        y = (obj["top"] + obj["bottom"]) / 2
        inside = any(x0 <= x <= x1 and top <= y <= bottom for x0, top, x1, bottom in boxes)
        # upright descarta o texto vertical da margem
        return obj["upright"] and not inside

    return page.filter(outside).extract_text()


def table_blocks():
    blocks = []
    title, section, header = "", "", []
    with pdfplumber.open(PDF) as pdf:
        for number in TABLE_PAGES:
            page = without_shading(pdf.pages[number - 1])
            for table in page.find_tables():
                for row, texts in zip(table.rows, table.extract()):
                    cells = [(box, clean(t)) for box, t in zip(row.cells, texts) if box and clean(t)]
                    if not cells:
                        continue
                    first = cells[0][1]
                    if first.startswith("Tabela"):
                        title, section = first, ""
                    elif first.startswith("Vacina") and first in ("Vacina", "Vacinas"):
                        # guarda o nome e a posição (esquerda, direita) de cada coluna
                        lefts = [box[0] for box, name in cells] + [page.width]
                        header = [(name, lefts[i], lefts[i + 1]) for i, (box, name) in enumerate(cells)]
                    elif len(cells) == 1:
                        section = first
                    else:
                        # o título da seção FeLV fica fora da tabela; não herdar o de raiva
                        if section.startswith("Raiva") and not first.startswith("Raiva"):
                            section = ""
                        parts = [". ".join(x for x in (title, section) if x), f"Vacina: {first}"]
                        for box, text in cells[1:]:
                            # a coluna é a que contém o meio da célula
                            middle = (box[0] + box[2]) / 2
                            name, left, right = next((h for h in header if h[1] <= middle < h[2]), header[-1])
                            # célula que atravessa várias colunas não pertence a uma só
                            if box[2] - box[0] > right - left + 40:
                                name = "Recomendação"
                            parts.append(f"{name}: {text}")
                        blocks.append({"page": number, "text": "\n".join(parts)})
    return blocks


if __name__ == "__main__":
    for block in table_blocks():
        print(f"--- p. {block['page']}\n{block['text']}\n")
