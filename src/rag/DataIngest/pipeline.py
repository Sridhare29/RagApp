r"""RAG over the .docx files in DataIngest/ExtDoc.

RAG = Retrieval-Augmented Generation. Instead of asking the AI model to answer
from memory, we first FIND the relevant parts of your documents, then give
those parts to the model together with the question.

Flow:
  1. load    - read the .docx files into text
  2. split   - cut the text into small chunks (models work better on short text)
  3. embed   - turn each chunk into a list of numbers that captures its meaning
  4. index   - store those numbers in FAISS, a fast similarity-search database
  5. retrieve- for a question, find the 4 chunks most similar in meaning
  6. answer  - send question + chunks to the LLM and print its reply

  Word files
   ↓
Load documents                 ← You know this
   ↓
Split into chunks              ← You know this
   ↓
Create embeddings              ← Convert chunks into numbers for searching
   ↓
Store in FAISS                 ← Keep a searchable index in memory
   ↓
Find relevant chunks           ← Search using your question
   ↓
Ask Ollama                     ← Give it the question and relevant chunks
   ↓
Answer


Which function does what?
Function	Simple meaning
load_documents()	Read the Word files.
build_vectorstore()	Split the text, create embeddings and build the FAISS index.
build_chain()	Prepare the prompt and choose Ollama or Groq.
answer()	Find relevant chunks and ask the model to answer.
chat()	Let you keep asking questions.
main()	Start everything in the correct order.


The LLM is Groq (cloud) if GROQ_API_KEY is set, otherwise a local Ollama model
(requires `ollama pull llama3.2`). Ollama must be running.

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

# ---- Settings ----
# Folder holding your .docx files (the "ExtDoc" folder next to this file)
EXT_DOC_DIR = Path(__file__).resolve().parent / "ExtDoc"
# Small model that converts text into meaning-numbers (runs on your laptop)
EMBEDDING_MODEL = "all-MiniLM-L6-v2"
# Cloud model name, used only when GROQ_API_KEY is set
GROQ_MODEL = "llama-3.3-70b-versatile"
# Local model name, must match what `ollama list` shows
OLLAMA_MODEL = "llama3.2"

# The instructions sent to the LLM. {today}, {context} and {question} are
# placeholders filled in at question time.
PROMPT = ChatPromptTemplate.from_template(
    "You are a helpful assistant answering questions about a document. "
    "Answer ONLY the question asked, briefly and directly (1-3 sentences). "
    "Do not repeat the context or add unrelated details. "
    "If dates are given, compute durations using today's date: {today}. "
    "If the answer is not in the context, say you don't know.\n\n"
    "Context:\n{context}\n\nQuestion: {question}"
)


def load_documents(folder: Path = EXT_DOC_DIR) -> list[Document]:
    """Step 1: read every .docx file in the folder into Document objects.

    Each Document holds the text (page_content) and info about where it
    came from (metadata).
    """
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
    """Steps 2-4: split into chunks, embed them, and store them in FAISS."""
    # ~500 characters per chunk; 80 characters overlap so sentences cut at a
    # boundary still appear whole in one of the chunks
    splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=80)
    chunks = splitter.split_documents(docs)
    # Converts text to numbers; similar meaning -> similar numbers
    embeddings = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL)
    # Build the searchable index (kept in memory, rebuilt on every run)
    return FAISS.from_documents(chunks, embeddings)


def format_docs(docs: list[Document]) -> str:
    """Join the retrieved chunks into one block of text for the prompt."""
    return "\n\n".join(d.page_content for d in docs)


def build_chain():
    """Choose the LLM and connect: prompt -> LLM -> plain-text output.

    Groq when GROQ_API_KEY is set, otherwise a local Ollama model.
    """
    if os.getenv("GROQ_API_KEY"):
        from langchain_groq import ChatGroq

        llm = ChatGroq(model=GROQ_MODEL, temperature=0)
    else:
        from langchain_ollama import ChatOllama

        llm = ChatOllama(model=OLLAMA_MODEL, temperature=0)
    # temperature=0 -> least random, most consistent answers.
    # The "|" pipes output of one step into the next (a LangChain "chain").
    return PROMPT | llm | StrOutputParser()


def active_llm() -> tuple[str, str]:
    """Which provider and model build_chain() will use."""
    if os.getenv("GROQ_API_KEY"):
        return "groq", GROQ_MODEL
    return "ollama", OLLAMA_MODEL


def answer_with_sources(
    question: str, vectorstore: FAISS, chain, k: int = 4
) -> tuple[str, list[str]]:
    """Steps 5-6: find the k most relevant chunks, then ask the LLM.

    Returns the answer and the file names the chunks came from.
    """
    retriever = vectorstore.as_retriever(search_kwargs={"k": k})
    docs = retriever.invoke(question)
    text = chain.invoke(
        {
            "context": format_docs(docs),
            "question": question,
            "today": date.today().isoformat(),
        }
    )
    sources = list(dict.fromkeys(d.metadata.get("source", "") for d in docs))
    return text, [s for s in sources if s]


def answer(question: str, vectorstore: FAISS, chain, k: int = 4) -> str:
    return answer_with_sources(question, vectorstore, chain, k)[0]


def chat(vectorstore: FAISS, chain) -> None:
    """Interactive loop: ask a question, print the answer, repeat."""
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
    """Entry point: build the index once, then answer one question or chat."""
    load_dotenv()  # loads settings (e.g. GROQ_API_KEY) from the .env file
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
