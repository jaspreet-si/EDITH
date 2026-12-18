"""Evaluation: retrieval, generation and agent quality measurement.

**Phase 8.** Not yet implemented.

Owns: retrieval metrics (Precision@K, Recall@K, Hit Rate, MRR, NDCG), generation metrics
(faithfulness, answer relevancy, answer correctness, context precision and recall,
hallucination detection), agent metrics (task completion, tool selection accuracy,
recovery rate, unauthorized action rate, human intervention rate, latency, cost per task),
and the golden datasets behind them.

Boundary: LLM-based judges measure quality only. Security properties — permissions, tenant
isolation, approval requirements — are asserted deterministically and never delegated to a
model.
"""
