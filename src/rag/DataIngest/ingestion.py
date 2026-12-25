
from pathlib import Path

from langchain_core.documents import Document

# Create documents
documents = [
    Document(
        page_content="Employees are eligible for 18 days of annual leave per year.",
        metadata={
            "source": "HR_Policy.pdf",
            "department": "HR",
            "category": "Leave Policy"
        }
    ),

    Document(
        page_content="Employees must obtain manager approval before applying for leave.",
        metadata={
            "source": "HR_Policy.pdf",
            "department": "HR",
            "category": "Approval Policy"
        }
    ),

    Document(
        page_content="Employees can carry forward unused leave according to company policy.",
        metadata={
            "source": "HR_Policy.pdf",
            "department": "HR",
            "category": "Leave Policy"
        }
    )
]

# for doc in documents:
#     print("Text:", doc.page_content)
#     print("Metadata:", doc.metadata)
#     print("------------------------")

from langchain_text_splitters import RecursiveCharacterTextSplitter

text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=50,
    chunk_overlap=10
)

chunks = text_splitter.split_documents(documents)

# for chunk in chunks:
#     print("Chunk:", chunk.page_content)
#     print("Metadata:", chunk.metadata)
#     print("------------------------")

#Ingesting and Parsing Text Data Using Document Loaders (LangChain)
from langchain_community.document_loaders import Docx2txtLoader

policy_path = Path(__file__).resolve().parent / "ExtDoc" / "SridharResumeATS.docx"
loader = Docx2txtLoader(str(policy_path))

documents = loader.load()

for doc in documents:
    print("Page Content:")
    print(doc.page_content)

    print("\nMetadata:")
    print(doc.metadata)

    print("-----------------------")

# Method	Purpose
# load()	Loads all documents immediately
# lazy_load()	Loads documents incrementally
# aload()	Asynchronously loads documents
# alazy_load()	Asynchronously loads documents incrementally
