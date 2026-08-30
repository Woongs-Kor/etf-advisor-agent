"""data/products/*.md 를 임베딩하여 pgvector에 적재."""

from src.db.vectorstore import embed_and_store, load_markdown_documents

if __name__ == "__main__":
    documents = load_markdown_documents()
    embed_and_store(documents)
