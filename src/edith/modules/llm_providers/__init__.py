"""LLM providers: the provider port, registry and adapters.

**Phase 6.** Not yet implemented.

Owns: the ``LLMProvider`` port (generate, stream, structured generation, tool calling,
token usage, model metadata, health), the provider registry, and the OpenAI and Anthropic
adapters.

Boundary: business logic depends on the port, never on a vendor SDK. Adding Gemini or a
local model must require no change outside this package. Provider credentials are resolved
here and never placed into a prompt.
"""
