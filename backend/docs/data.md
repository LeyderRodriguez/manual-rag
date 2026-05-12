# Data

This folder is not versioned. Each developer maintains a local copy.

## Current structure

```
data/
├── manuals/
│   ├── robot/nachi/
│   ├── plc/siemens/
│   ├── camara/mindvision/
│   ├── driver/igus/
│   └── protocols/opcua/
└── _metadata/
    └── index.json
```

## `_metadata/index.json`

Catalog of all manuals known to the system. Used by `scripts/run_ingest.py` to locate PDFs and drive ingestion.

Each entry has:

| Field | Description |
|-------|-------------|
| `id` | Matches the PDF stem — becomes `doc_id` in ChromaDB metadata (document identifier, not page number) |
| `file` | PDF filename |
| `path` | Path relative to `data/manuals/` |
| `manufacturer` | e.g. `nachi`, `siemens`, `mindvision` |
| `equipment_type` | e.g. `robot`, `plc`, `camera` |
| `language` | ISO code: `en`, `es`, `de` |
| `description` | One-paragraph summary of the document content |

Note: In ChromaDB, `source` is reserved by PyMuPDFReader for the page number (int). The catalog `id` is stored as `doc_id` in chunk metadata.

To add a new manual: place the PDF in the correct subfolder and add an entry here. The ingestion script will pick it up automatically on the next run.

See `docs/decisions/data_catalog.md` for the field design rationale.