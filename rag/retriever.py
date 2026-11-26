"""
Recherche dans la base RAG (agent Interprétation).

Les documents (rag/playbooks/*.md et rag/corpus/*.md) sont découpés par section (titres « ## »).
On cherche les sections les plus proches de la question avec TF-IDF (scikit-learn) :
simple, rapide, sans GPU et sans téléchargement.

Usage :
    python rag/retriever.py "pairs inconnus retard de synchronisation"
"""

import re
import sys
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

RAG_DIR = Path(__file__).resolve().parent
SOURCES = [RAG_DIR / "playbooks", RAG_DIR / "corpus"]

_index = None


def load_chunks():
    chunks = []
    for folder in SOURCES:
        for f in sorted(folder.glob("*.md")):
            if f.name == "README.md":
                continue
            text = f.read_text(encoding="utf-8")
            title = text.splitlines()[0].lstrip("# ").strip()
            for section in re.split(r"\n(?=## )", text):
                heading = section.splitlines()[0].lstrip("# ").strip()
                chunks.append({"source": f.name, "titre": f"{title} — {heading}", "texte": section.strip()})
    return chunks


def build_index():
    chunks = load_chunks()
    vectorizer = TfidfVectorizer(lowercase=True, strip_accents="unicode", ngram_range=(1, 2), sublinear_tf=True)
    matrix = vectorizer.fit_transform([c["titre"] + "\n" + c["texte"] for c in chunks])
    return {"chunks": chunks, "vectorizer": vectorizer, "matrix": matrix}


def retrieve(query: str, k: int = 4):
    """Renvoie les k sections les plus proches : [{source, titre, texte, score}]."""
    global _index
    if _index is None:
        _index = build_index()
    scores = cosine_similarity(_index["vectorizer"].transform([query]), _index["matrix"])[0]
    best = scores.argsort()[::-1][:k]
    return [{**_index["chunks"][i], "score": round(float(scores[i]), 3)} for i in best if scores[i] > 0]


if __name__ == "__main__":
    for r in retrieve(" ".join(sys.argv[1:]) or "eclipse pairs honnêtes"):
        print(f"{r['score']:.3f}  {r['source']:<24} {r['titre']}")
