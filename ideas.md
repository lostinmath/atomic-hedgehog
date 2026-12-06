# Experiment ideas

## When does reranking help?

Build a teaching notebook that separates candidate retrieval failures from ranking failures. For each labeled query, freeze the top 50 retrieved passages and compare the top five before and after reranking.

Report how often a relevant passage is missing from all 50, how often reranking promotes one into the top five, and how often it pushes the last relevant passage out. Show one example per outcome and let readers predict the result before revealing the rankings.
