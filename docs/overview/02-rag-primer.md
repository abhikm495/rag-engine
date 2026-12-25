# RAG primer

## What is RAG?

**RAG (Retrieval-Augmented Generation)** retrieves relevant text from an external knowledge base (often a vector database) **before** calling a large language model, then passes those passages as **context** to reduce hallucinations and support private documents.

Typical pipeline:

1. **Indexing**: Split documents → embed → store in a vector DB (this project uses Chroma; see [Chroma docs](https://docs.trychroma.com/)).
2. **Retrieval**: User question (optionally rewritten with history) → similarity search → several chunks.
3. **Generation**: Concatenate chunks and the question in the prompt → LLM streams output; often with citation markers such as `[citation:1]`.

## Mapping to this project

- Chunking and embeddings: `modules/knowledge/document_processor.py`
- Retrieval and LCEL chains: `modules/chat/rag_service.py` (LangChain 1.x; see [LangChain docs](https://python.langchain.com/docs/))
- Vector store abstraction: `shared/vector_store/`

## Further reading

| Resource | Description |
|----------|-------------|
| [LangChain RAG concepts](https://python.langchain.com/docs/concepts/rag/) | Framework terminology and patterns |
| [OpenAI Embeddings guide](https://platform.openai.com/docs/guides/embeddings) | General embedding concepts (third-party compatible APIs are similar) |
| [RAGAS](https://docs.ragas.io/) | Retrieval and answer quality evaluation |