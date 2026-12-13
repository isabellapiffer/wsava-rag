from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from search import ask

app = FastAPI()


class Question(BaseModel):
    question: str
    previous: str = ""


@app.post("/ask")
def answer_question(body: Question):
    answer, question = ask(body.question, body.previous)
    return {"answer": answer, "question": question}


app.mount("/", StaticFiles(directory="static", html=True))
