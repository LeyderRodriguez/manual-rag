# CLAUDE.md

## Project

RAG system for querying technical manuals (Nachi, Siemens, MindVision).

## Stack

- **Package manager**: UV (`pyproject.toml`)
- **Python**: 3.12.13 (pinned in `.python-version`)

## Architecture

Two pipelines sharing the vector store as bridge:

- Ingesta:  extraction → chunking → embeddings → vectorstore
- Query:    vectorstore → retrieval → llm → response

Each layer has an abstract contract — swap any component without breaking others.

## Guidelines

- Code in English
- Type hints on all public functions
- Dependency injection — pass dependencies as parameters, no hardcoding
- Explicit errors — never silent except blocks
- No hardcoded paths or API keys — use .env
- PDFs and storage/ are local only, never committed