import time

from search import retrieve, rewrite

# (pergunta, pergunta anterior, páginas onde está a resposta)
CASES = [
    ("qual idade para vacinar contra a gripe em cães?", "", {13}),
    ("gato com FeLV pode ser vacinado?", "", {28}),
    ("não podem ser vacinados com outras vacinas?", "gato com FeLV pode ser vacinado?", {28, 29}),
    ("com que idade começa a vacina de FeLV?", "", {18}),
    ("qual idade mínima para vacinar contra gripe em gatos?", "", {17}),
    ("posso vacinar filhote de 3 meses contra leishmaniose?", "", {13, 14}),
    ("qual vacina de panleucopenia usar em gata gestante?", "", {17}),
    ("qual a idade da primeira vacina em gatos?", "", {17}),
    ("a vacina da giardia é recomendada para cães?", "", {14}),
    ("a vacina de leptospirose é recomendada para cães?", "", {12}),
    ("quais análises de risco?", "a vacina de clamidiose em gatos é obrigatória?", {19}),
    ("quantas doses de polivalente devo fazer num cão?", "", {12}),
]

found = {5: 0, 10: 0, 15: 0}
for question, previous, expected in CASES:
    pages = [page for page, text in retrieve(rewrite(question, previous))]
    position = next((i for i, page in enumerate(pages, start=1) if page in expected), None)
    for k in found:
        found[k] += position is not None and position <= k
    print(f"{position or '--'}\t{question}\t{pages}")
    time.sleep(21)  # a Voyage gratuita aceita 3 pedidos por minuto

for k, total in found.items():
    print(f"recall@{k}: {total} de {len(CASES)}")
