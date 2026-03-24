# Changelog

## v1.2.5 - 2026-03-24

- Normalize root OpenAI-compatible `api_url` values to `/v1` before creating embedding clients.
- Raise a clearer error when the embedding endpoint returns HTML or plain text instead of a JSON embedding payload.
- Sync the fork with the current local provider fallback and batching behavior.

## v1.1.0

- Added model-group-based provider aggregation for compatible embedding endpoints.
- Added async batch dispatch and embedding cache support.
- Added Gemini provider support alongside OpenAI and Ollama.