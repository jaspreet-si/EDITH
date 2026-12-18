"""Multimodal: modality-specific document processing.

**Phase 8.** Not yet implemented.

Owns: parsers for PDF, DOCX, TXT, Markdown, CSV, Excel, images, audio, video and source
code, including OCR and transcription.

Boundary: parsers run in workers with resource bounds, never inline in the API process. A
malformed or hostile file must degrade one job, not take down a request handler. Extracted
text is untrusted input.
"""
