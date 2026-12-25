import json
import time
from fastapi import FastAPI
from pydantic import BaseModel
from contextlib import asynccontextmanager
from graph import app as graph_app, resources
from answer import SNAPSHOT, DISCLAIMER
from fastapi.staticfiles import StaticFiles

@asynccontextmanager
async def lifespan(app):
    resources()  # load the models when the server starts, so the first question is fast
    yield


api = FastAPI(title="FCA Notebook API", lifespan=lifespan)


# What the website sends us
class Question(BaseModel):
    question: str


@api.post("/ask")
def ask(q: Question):
    final = graph_app.invoke({"question": q.question, "started": time.time()})
    r = final["result"]
    verified = final.get("verified", [])
    return {
        "question": q.question,
        "evidence_level": r.get("evidence_level"),
        "answer": r.get("answer", ""),
        "missing": r.get("missing", ""),
        "needs_review": final.get("needs_review", False),
        "review_reasons": final.get("review_reasons", []),
        "sources": [
            {
                "id": p["id"],
                "type": p["type"],
                "provision_date": p["provision_date"],
                "text": p["text"],
                "source_url": p["source_url"],
            }
            for p in final.get("rules", [])
            if p["id"] in verified
        ],
        "snapshot": SNAPSHOT,
        "disclaimer": DISCLAIMER,
    }


@api.get("/report-card")
def report_card():
    # The fresh test set: 50 questions the app had never seen
    with open("evals/report_card_fresh.json", encoding="utf-8") as f:
        return json.load(f)


api.mount("/", StaticFiles(directory="web", html=True), name="web")
