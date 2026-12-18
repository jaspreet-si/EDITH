"""Intelligence: model routing, prompts, budgets and cost.

**Phase 6.** Not yet implemented.

Owns: ``model_configs``, the model router (complexity, context window, tool support,
multimodality, latency, cost, availability), the prompt manager, token budget enforcement
and usage/cost tracking.

Boundary: model names are never hardcoded in calling code. They are resolved here from
validated configuration and database records, so a provider outage or a price change is a
configuration edit rather than a deployment.
"""
