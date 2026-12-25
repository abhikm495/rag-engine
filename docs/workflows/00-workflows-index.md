# Business flow overview and index

## Module index

| Module | File | Core function |
|--------|------|---------------|
| [Authentication](./01-auth.md) | app.modules.auth | Register / login / JWT |
| [Knowledge base](./02-knowledge-base.md) | app.modules.knowledge | Upload / process / retrieve documents |
| [Chat](./03-chat.md) | app.modules.chat | Streaming RAG chat |
| [Evaluation](./04-evaluation.md) | app.modules.evaluation | RAGAS evaluation |
| [LLM configuration](./05-llm-config.md) | app.modules.llm_config | Multi-config management |

## Flow dependency diagram

```
Authentication (required)
  │
  ▼
LLM configuration (required)
  │
  ▼
Knowledge base (optional)
  │
  ▼
Chat ──────► Knowledge base
  │              │
  │              ▼
  │         Document processing
  │              │
  ▼              ▼
RAG retrieval ◄──┘
  │
  ▼
Evaluation
```

## Core flow overview

### 1. User registration → LLM configuration

```
Register → Save LLM/embedding configuration → Activate configuration
```

### 2. Knowledge base build-out

```
Create knowledge base → Upload documents → Background processing → Chroma vector storage
```

### 3. RAG chat

```
Create chat → Link knowledge bases → Send message (optional rag_options) → Modular retrieval → Generate → SSE (citations + body)
```

### 4. RAG evaluation

```
Create evaluation task → Add test cases → Trigger evaluation → Retrieve / generate / score → Aggregate results
```

## Detailed module docs

### [Authentication module](./01-auth.md)

User registration, login, and JWT token management using OAuth2 password grant.

### [Knowledge base module](./02-knowledge-base.md)

Document upload, parsing, chunking, vector storage, and retrieval testing.

### [Chat module](./03-chat.md)

Streaming RAG chat over knowledge bases, multi-KB linking, configurable retrieval pipeline (default Native vector search; optional query rewrite, multi-KB, hybrid, multi-route, rerank, parent-child chunks, etc.). See that document for details.

### [Evaluation module](./04-evaluation.md)

Automated RAG evaluation with the RAGAS metric suite.

### [LLM configuration module](./05-llm-config.md)

Multiple LLM/embedding configurations; supports OpenAI / Ollama.