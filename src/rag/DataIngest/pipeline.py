"""RAG over the .docx files in DataIngest/ExtDoc.

Flow: load docx -> split -> embed (HuggingFace) -> FAISS -> retrieve -> answer.
The LLM is Groq if GROQ_API_KEY is set, otherwise a local Ollama model
(requires `ollama pull llama3.2`).

Chat (from this folder):  ..\..\..\.venv\Scripts\python.exe pipeline.py
One-shot:                 ..\..\..\.venv\Scripts\python.exe pipeline.py "What are Sridhar's skills?"
"""

import os
import sys
from datetime import date
from pathlib import Path

from dotenv import load_dotenv
from langchain_community.document_loaders import Docx2txtLoader
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

EXT_DOC_DIR = Path(__file__).resolve().parent / "ExtDoc"
EMBEDDING_MODEL = "all-MiniLM-L6-v2"
GROQ_MODEL = "llama-3.3-70b-versatile"

OLLAMA_MODEL = "llama3.2"

PROMPT = ChatPromptTemplate.from_template(
    "You are a helpful assistant answering questions about a document. "
    "Answer ONLY the question asked, briefly and directly (1-3 sentences). "
    "Do not repeat the context or add unrelated details. "
    "If dates are given, compute durations using today's date: {today}. "
    "If the answer is not in the context, say you don't know.\n\n"
    "Context:\n{context}\n\nQuestion: {question}"
)


def load_documents(folder: Path = EXT_DOC_DIR) -> list[Document]:
    docs: list[Document] = []
    # "~$" prefix marks Word lock files for open documents
    for path in sorted(folder.glob("*.docx")):
        if path.name.startswith("~$"):
            continue
        for doc in Docx2txtLoader(str(path)).load():
            doc.metadata["source"] = path.name
            docs.append(doc)
    if not docs:
        raise FileNotFoundError(f"No .docx files found in {folder}")
    return docs


def build_vectorstore(docs: list[Document]) -> FAISS:
    splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=80)
    chunks = splitter.split_documents(docs)
    embeddings = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL)
    return FAISS.from_documents(chunks, embeddings)


def format_docs(docs: list[Document]) -> str:
    return "\n\n".join(d.page_content for d in docs)


def build_chain():
    """Groq when GROQ_API_KEY is set, otherwise a local Ollama model."""
    if os.getenv("GROQ_API_KEY"):
        from langchain_groq import ChatGroq

        llm = ChatGroq(model=GROQ_MODEL, temperature=0)
    else:
        from langchain_ollama import ChatOllama

        llm = ChatOllama(model=OLLAMA_MODEL, temperature=0)
    return PROMPT | llm | StrOutputParser()


def answer(question: str, vectorstore: FAISS, chain, k: int = 4) -> str:
    retriever = vectorstore.as_retriever(search_kwargs={"k": k})
    context = format_docs(retriever.invoke(question))
    return chain.invoke(
        {"context": context, "question": question, "today": date.today().isoformat()}
    )


def chat(vectorstore: FAISS, chain) -> None:
    print("Ask questions about your documents. Type 'exit' to quit.\n")
    while True:
        try:
            question = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not question:
            continue
        if question.lower() in {"exit", "quit", "q"}:
            break
        try:
            print(f"\nBot: {answer(question, vectorstore, chain)}\n")
        except Exception as exc:
            print(f"\nBot: Sorry, something went wrong: {exc}\n")


def main() -> None:
    load_dotenv()
    print("Loading documents and building index...")
    vectorstore = build_vectorstore(load_documents())
    chain = build_chain()

    if len(sys.argv) > 1:
        question = " ".join(sys.argv[1:])
        print(f"Q: {question}\n")
        print(answer(question, vectorstore, chain))
    else:
        chat(vectorstore, chain)


if __name__ == "__main__":
    main()
