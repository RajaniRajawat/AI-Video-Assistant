
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document

CHROMA_DIR = "vector_db"
COLLECTION_NAME = "meeting_transcript"
EMBEDDING_MODEL = "all-MiniLM-L6-v2"


def get_embeddings():
    return HuggingFaceEmbeddings(
        model_name=EMBEDDING_MODEL,
        model_kwargs={"device": "cpu"},
    )


def build_vector_store(transcript: str) -> Chroma:
    print("Building vector store...")

    # Check transcript
    if not transcript or not transcript.strip():
        raise ValueError("Transcript is empty. Cannot create embeddings.")

    print("Transcript length:", len(transcript))
    print("Transcript preview:", repr(transcript[:300]))

    # Split transcript into chunks
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=50
    )

    chunks = splitter.split_text(transcript)

    print("Total chunks:", len(chunks))

    # Check chunks
    if not chunks:
        raise ValueError("No chunks generated from transcript.")

    # Create documents
    docs = [
        Document(
            page_content=chunk,
            metadata={"chunk_index": i}
        )
        for i, chunk in enumerate(chunks)
    ]

    print("Total documents:", len(docs))

    # Initialize embeddings
    embeddings = get_embeddings()

    # Delete previous collection
    try:
        Chroma(
            collection_name=COLLECTION_NAME,
            embedding_function=embeddings,
            persist_directory=CHROMA_DIR,
        ).delete_collection()
        print("Previous collection deleted.")
    except Exception as e:
        print("No previous collection to delete:", e)

    # Create new vector store
    vector_store = Chroma.from_documents(
        documents=docs,
        embedding=embeddings,
        collection_name=COLLECTION_NAME,
        persist_directory=CHROMA_DIR,
    )

    print("Vector store created successfully!")

    return vector_store


def get_retriever(vector_store: Chroma, k: int = 4):
    return vector_store.as_retriever(
        search_type="similarity",
        search_kwargs={"k": k}
    )
