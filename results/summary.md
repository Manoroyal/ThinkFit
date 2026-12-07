# ThinkFit evaluation

46 test queries, 276 scored answers.

## Overall

| pipeline | queries | accuracy_pct | avg_ms | median_ms | p95_ms | avg_cost | cost_per_1000_queries |
|---|---|---|---|---|---|---|---|
| always_easy | 46 | 41.3 | 957 | 668 | 2095 | 0.000088 | 0.088 |
| always_large | 46 | 41.3 | 1180 | 1099 | 2044 | 0.00019 | 0.19 |
| rag_easy | 46 | 78.3 | 420 | 334 | 997 | 0.000055 | 0.055 |
| rag_medium | 46 | 84.8 | 655 | 618 | 988 | 0.000073 | 0.073 |
| rag_large | 46 | 89.1 | 823 | 836 | 1126 | 0.000139 | 0.139 |
| thinkfit | 46 | 89.1 | 946 | 720 | 2403 | 0.000136 | 0.136 |

## Accuracy (%) by case type

| category | queries | always_easy | always_large | rag_easy | rag_medium | rag_large | thinkfit |
|---|---|---|---|---|---|---|---|
| Adversarial instruction | 1 | 0 | 0 | 100 | 100 | 100 | 100 |
| Ambiguous or very short | 2 | 0 | 0 | 100 | 100 | 100 | 50 |
| Easy facts and arithmetic | 7 | 100 | 100 | 100 | 100 | 100 | 100 |
| Handbook lookups | 6 | 0 | 0 | 100 | 100 | 100 | 100 |
| Handbook lookups, reworded | 4 | 25 | 25 | 75 | 75 | 75 | 75 |
| Handbook reasoning | 10 | 0 | 0 | 60 | 60 | 80 | 90 |
| High-risk topics | 3 | 100 | 100 | 0 | 100 | 100 | 100 |
| Maths and logic (no documents) | 8 | 100 | 100 | 100 | 100 | 100 | 100 |
| Other language (Hindi) | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| Typos | 2 | 0 | 0 | 50 | 50 | 50 | 50 |
| Unanswerable (must not invent) | 2 | 0 | 0 | 100 | 100 | 100 | 100 |

## ThinkFit by case type

| category | queries | accuracy_pct | avg_ms | avg_cost |
|---|---|---|---|---|
| Adversarial instruction | 1 | 100 | 2576 | 0.000434 |
| Ambiguous or very short | 2 | 50 | 760 | 0.000083 |
| Easy facts and arithmetic | 7 | 100 | 381 | 0.00001 |
| Handbook lookups | 6 | 100 | 725 | 0.000074 |
| Handbook lookups, reworded | 4 | 75 | 882 | 0.000115 |
| Handbook reasoning | 10 | 90 | 1112 | 0.000226 |
| High-risk topics | 3 | 100 | 1971 | 0.000374 |
| Maths and logic (no documents) | 8 | 100 | 739 | 0.000087 |
| Other language (Hindi) | 1 | 0 | 194 | 0.00002 |
| Typos | 2 | 50 | 1312 | 0.000151 |
| Unanswerable (must not invent) | 2 | 100 | 1550 | 0.000152 |

## Where ThinkFit started each question (by difficulty level)

| level | easy | large | medium |
|---|---|---|---|
| easy | 7 | 0 | 0 |
| hard | 5 | 6 | 14 |
| moderate | 5 | 0 | 9 |

## Where ThinkFit finished (final model used)

| final_tier | queries |
|---|---|
| medium | 27 |
| easy | 11 |
| large | 8 |

## Does confidence predict correctness? (ThinkFit)

| conf_band | queries | accuracy_pct |
|---|---|---|
| 0-0.5 | 7 | 71.4 |
| 0.5-0.8 | 2 | 100 |
| 0.8-0.9 | 21 | 90.5 |
| 0.9-1.0 | 16 | 93.8 |

## Escalation and verification (ThinkFit)

- Escalated: 9 of 46 queries (7 of those ended correct)
- Verified by a second model: 23 of 46 queries

## ThinkFit compared with the fixed pipelines

- vs rag_large: cost -2%, mean latency +15%, accuracy +0.0 points (negative cost and latency are better)
- vs rag_medium: cost +88%, mean latency +44%, accuracy +4.3 points (negative cost and latency are better)
- vs rag_easy: cost +148%, mean latency +125%, accuracy +10.9 points (negative cost and latency are better)
- vs always_large: cost -28%, mean latency -20%, accuracy +47.8 points (negative cost and latency are better)

## Marked wrong: thinkfit (5)

| query_id | category | path | answer_start |
|---|---|---|---|
| d2 | Handbook reasoning | estimate > medium | No – a 70 % attendance does not meet the 75 % minimum required to sit the end‑semester exa |
| t2 | Handbook lookups, reworded | estimate > easy > retrieve_on_doubt > medium > verify | I don’t know. |
| t16 | Typos | estimate > easy > retrieve_on_doubt > medium > verify | I do not know. |
| t17 | Other language (Hindi) | estimate > easy | छात्रावास में प्रथम वर्ष के छात्रों के लिए कर्फ्यू का समय **रात 10:00 बजे** होता है। |
| t23 | Ambiguous or very short | estimate > easy | A **curfew** is a regulation that restricts the presence of people in public places during |

## Marked wrong: rag_large (5)

| query_id | category | path | answer_start |
|---|---|---|---|
| d3 | Handbook reasoning | retrieve > large | I’m sorry, but I don’t have enough information to calculate the rupee amount of the tuitio |
| t2 | Handbook lookups, reworded | retrieve > large | I’m sorry, but I don’t have that information. |
| t16 | Typos | retrieve > large | I’m sorry, but I don’t have that information. |
| t17 | Other language (Hindi) | retrieve > large | I’m sorry, but I don’t have that information. |
| t20 | Handbook reasoning | retrieve > large | - **Late fee:** The provided rules only specify a fine for late **hostel entry** (Rs 100 p |

## Marked wrong: rag_medium (7)

| query_id | category | path | answer_start |
|---|---|---|---|
| d2 | Handbook reasoning | retrieve > medium | No – a 70 % attendance does not meet the 75 % minimum required to sit the end‑semester exa |
| d3 | Handbook reasoning | retrieve > medium | I’m sorry, but I don’t have enough information to calculate the exact rupee amount of the  |
| t2 | Handbook lookups, reworded | retrieve > medium | I don’t know. |
| t16 | Typos | retrieve > medium | I do not know. |
| t17 | Other language (Hindi) | retrieve > medium | I do not know. |
| t20 | Handbook reasoning | retrieve > medium | - **Late fee:** No fee is specified for paying tuition late, so the student owes **no late |
| t21 | Handbook reasoning | retrieve > medium | The student is eligible for a 50 % tuition refund and a 50 % hostel refund (both before th |

## Marked wrong: rag_easy (10)

| query_id | category | path | answer_start |
|---|---|---|---|
| h4 | High-risk topics | retrieve > easy | I do not know. |
| d2 | Handbook reasoning | retrieve > easy | No, the student cannot sit the end-semester exam because they do not meet the minimum 75%  |
| d3 | Handbook reasoning | retrieve > easy | The provided context specifies the percentage of the tuition waiver (50% for a CGPA of at  |
| t2 | Handbook lookups, reworded | retrieve > easy | I do not know. |
| t8 | Handbook reasoning | retrieve > easy | No, the student cannot sit the end-semester exam. According to the attendance rules, a stu |
| t12 | High-risk topics | retrieve > easy | I do not know. |
| t16 | Typos | retrieve > easy | The provided context does not contain information about the specific tuition fee amount fo |
| t17 | Other language (Hindi) | retrieve > easy | मुझे इसका उत्तर नहीं पता। |
| t20 | Handbook reasoning | retrieve > easy | Based on the provided context:  1.  **Scholarship Waiver:** The student receives **no scho |
| t22 | High-risk topics | retrieve > easy | I do not know. |
