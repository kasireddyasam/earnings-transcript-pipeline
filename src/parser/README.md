# src/parser

Turns a downloaded PDF into structured data.

## Flow

```
PDF file
  → PdfTextExtractor.extract()   (pdf_text_extractor.py)  → full_text, commentary_text, qa_text,
                                                              moderator_lines, pdf_quarter, pdf_call_date
  → StructuralParser.parse()     (structural_parser.py)   → keyword_counts, management,
                                                              qa_participants, estimated_duration_min
                                                              (no LLM — pure regex/keyword matching)
  → LlmParser.parse()            (llm_parser.py)           → LLM-extracted JSON: management,
                                                              analysts, summary bullets, concerns, etc.
```

## Files

- **`pdf_text_extractor.py`** — reads the PDF with PyMuPDF, splits it into the opening management
  commentary and the Q&A section (by matching moderator phrases like "we will now begin the
  question and answer session"), and pulls the quarter/call-date printed on the PDF itself (the
  PDF is treated as the source of truth over BSE's sometimes-vague announcement metadata).
- **`structural_parser.py`** — no-LLM extraction driven by `config/keywords.yaml`: counts keyword
  occurrences (margin, guidance, order book, ...), finds the management list from the title-page
  block, and finds Q&A participants (name + firm) from moderator introduction phrasing.
- **`llm_parser.py`** — `LlmParser` sends the commentary + Q&A text (plus moderator lines, used
  for reliable analyst name/firm extraction) to an LLM and parses back structured JSON. Provider
  is swappable via `settings.LLM_PROVIDER` ("groq" or "ollama") — see root `ARCHITECTURE.md` for
  why. The prompt explicitly forbids inventing data not present in the transcript.
