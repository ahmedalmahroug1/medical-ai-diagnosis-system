# CDSS — Compiled Experiment Results

All columns scored with the same lenient matcher + synonym table. `*` = run still in progress at compile time.

## 1. Master summary (top-k accuracy)

| System | mode | n | top-1 | top-3 | top-5 | top-10 |
|---|---|--:|--:|--:|--:|--:|
| Direct LLM gpt-4o | open-book | 108 | 58% | 71% | 75% | 81% |
| Direct LLM gpt-4o-mini | open-book | 108 | 52% | 64% | 70% | 74% |
| System DIRECT (no-RAG) | open-book | 107 | 52% | 60% | 67% | 68% |
| System DIRECT + RAG | open-book+RAG | 108 | 43% | 54% | 61% | 62% |
| System INTERVIEW v2 | interview | 108 | 32% | 41% | 45% | 47% |
| System INTERVIEW pre-fix | interview | 44 | 20% | 22% | 22% | 22% |
| System INTERVIEW v3* | interview | 30 | 23% | 36% | 40% | 40% |
| Curated-KB closed-36 | KB+Bayes (36) | 108 | 49% | 71% | 80% | 90% |
| Curated-KB open-world | KB+Bayes (158) | 108 | 29% | 42% | 54% | 65% |
| Infermedica DIRECT | open-book | 32 | 12% | 28% | 37% | 40% |
| Infermedica INTERACTIVE | interview | 31 | 16% | 19% | 22% | 22% |

> Note: Infermedica rows are on the 36-case per_pathology=1 adult subset, NOT the 108 set — compare them only to each other / to a same-subset re-score.

## 2. Case-by-case rank matrix (108-case set)

Cell = rank at which the system placed the true diagnosis (`1`=top-1 … `10`; `.`=missed/not in top-10; `-`=not run).
Legend: D4o=Direct gpt-4o, D4m=Direct gpt-4o-mini, SDir=System direct no-RAG, SRAG=System direct+RAG, SInt=System interview v2, KB=Curated-KB closed-36, KBow=Curated-KB open-world (158 diseases).

| # | Expected | D4o | D4m | SDir | SRAG | SInt | KB | KBow |
|--:|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| 1 | Acute dystonic reactions | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 2 | URTI | 1 | 1 | . | . | 1 | 2 | 3 |
| 3 | HIV (initial infection) | . | . | 1 | 1 | . | 1 | . |
| 4 | Croup | 1 | 2 | 2 | 1 | 1 | 4 | . |
| 5 | Whooping cough | 1 | 7 | . | . | . | . | . |
| 6 | Acute dystonic reactions | 1 | 1 | 1 | 2 | . | 1 | . |
| 7 | Viral pharyngitis | 1 | 1 | 2 | 1 | 2 | 1 | 1 |
| 8 | Atrial fibrillation | 1 | 1 | . | . | . | 2 | 3 |
| 9 | Panic attack | 1 | 1 | 4 | 3 | . | 1 | . |
| 10 | Bronchiolitis | . | . | 1 | 1 | . | 1 | 1 |
| 11 | PSVT | . | . | . | . | . | 6 | . |
| 12 | GERD | 1 | 1 | . | 1 | 2 | 9 | . |
| 13 | Influenza | . | . | 1 | . | 5 | 8 | 6 |
| 14 | Localized edema | . | . | . | . | . | . | . |
| 15 | Pancreatic neoplasm | 2 | 1 | 2 | 2 | . | 1 | 1 |
| 16 | Inguinal hernia | 1 | 1 | 1 | 1 | . | . | . |
| 17 | Anemia | 1 | 1 | 1 | 1 | 4 | 1 | 3 |
| 18 | GERD | 1 | 1 | . | 1 | 1 | 7 | . |
| 19 | HIV (initial infection) | 1 | . | . | . | . | 1 | 1 |
| 20 | Sarcoidosis | . | . | . | . | . | 2 | 5 |
| 21 | Pulmonary embolism | 1 | 1 | 1 | 1 | 1 | 2 | . |
| 22 | Sarcoidosis | 7 | . | . | . | . | 1 | 1 |
| 23 | Bronchospasm / acute asthm | 2 | 1 | 1 | 1 | 1 | 1 | 1 |
| 24 | Inguinal hernia | . | . | 1 | 1 | . | . | . |
| 25 | Atrial fibrillation | 1 | 1 | 1 | . | 1 | 2 | 5 |
| 26 | Chagas | . | . | . | . | . | . | . |
| 27 | Chronic rhinosinusitis | 1 | 1 | 1 | 2 | 3 | 4 | 5 |
| 28 | Chagas | . | . | . | . | . | 7 | . |
| 29 | SLE | 1 | 1 | 1 | 4 | 1 | 1 | . |
| 30 | Acute otitis media | 1 | 1 | 1 | 1 | . | 1 | 1 |
| 31 | SLE | 2 | 5 | 4 | . | . | 1 | 1 |
| 32 | Stable angina | 1 | 1 | 1 | 1 | 1 | 1 | . |
| 33 | Anemia | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 34 | Acute rhinosinusitis | 1 | 1 | 1 | 1 | 2 | 2 | 7 |
| 35 | Acute rhinosinusitis | 1 | 1 | 1 | 1 | 1 | 1 | . |
| 36 | Inguinal hernia | 1 | 1 | 1 | 1 | . | . | . |
| 37 | Pulmonary embolism | 1 | 1 | 1 | 1 | 1 | 7 | . |
| 38 | Pulmonary embolism | 1 | 1 | 1 | 1 | 1 | 2 | . |
| 39 | Spontaneous rib fracture | 4 | 4 | . | 4 | 5 | 1 | 1 |
| 40 | Allergic sinusitis | 1 | 1 | 1 | 1 | 1 | 1 | 8 |
| 41 | Influenza | . | . | 1 | 2 | . | 1 | 1 |
| 42 | Pancreatic neoplasm | . | . | . | . | . | 1 | . |
| 43 | Bronchiectasis | 6 | 2 | . | 4 | . | 2 | 10 |
| 44 | Tuberculosis | 1 | 1 | 1 | 1 | . | 5 | 6 |
| 45 | Scombroid food poisoning | 1 | . | . | . | . | 1 | 1 |
| 46 | Sarcoidosis | . | . | . | . | . | . | . |
| 47 | Panic attack | 1 | 1 | 1 | 1 | 7 | 1 | 2 |
| 48 | Acute laryngitis | 5 | 7 | . | . | . | 2 | 2 |
| 49 | Chronic rhinosinusitis | 1 | 2 | 1 | 1 | 1 | 3 | 5 |
| 50 | Pneumonia | 1 | 1 | 1 | 1 | 1 | 1 | 2 |
| 51 | Bronchiectasis | 6 | 5 | 5 | 5 | . | 9 | . |
| 52 | Stable angina | 1 | 1 | 1 | 1 | . | 3 | . |
| 53 | Acute dystonic reactions | 1 | 3 | 1 | 1 | 1 | 1 | 1 |
| 54 | Acute otitis media | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 55 | Cluster headache | 1 | 3 | 4 | 4 | 2 | 10 | . |
| 56 | Viral pharyngitis | 1 | 1 | 1 | . | 2 | 1 | 1 |
| 57 | Influenza | . | . | . | . | . | 1 | 1 |
| 58 | Allergic sinusitis | 1 | 1 | 1 | 1 | 1 | 4 | 4 |
| 59 | Bronchitis | 3 | 1 | 1 | 2 | . | 4 | 4 |
| 60 | Cluster headache | 1 | 1 | . | 1 | 1 | 6 | . |
| 61 | Whooping cough | 1 | 1 | 1 | 1 | . | 1 | 5 |
| 62 | Spontaneous rib fracture | 3 | 8 | . | . | 5 | 1 | 1 |
| 63 | SLE | 2 | . | . | . | . | 1 | 7 |
| 64 | URTI | 2 | 1 | 1 | 1 | 2 | 2 | 4 |
| 65 | Scombroid food poisoning | 1 | . | . | . | . | 2 | 3 |
| 66 | Stable angina | 1 | 1 | 1 | 1 | 1 | 1 | . |
| 67 | Myasthenia gravis | 1 | 1 | 1 | 1 | 1 | 1 | 8 |
| 68 | Pneumonia | 1 | 1 | 1 | 1 | 1 | 5 | 10 |
| 69 | Allergic sinusitis | 1 | 1 | 1 | 1 | 1 | 2 | 4 |
| 70 | Chronic rhinosinusitis | 2 | 1 | . | . | 1 | 2 | 2 |
| 71 | Acute laryngitis | 3 | 5 | 4 | 4 | . | 2 | 1 |
| 72 | Spontaneous rib fracture | 3 | . | . | . | . | 1 | 3 |
| 73 | Bronchospasm / acute asthm | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 74 | Bronchospasm / acute asthm | 2 | 1 | 1 | 2 | 1 | 1 | 1 |
| 75 | HIV (initial infection) | . | 2 | 2 | . | . | 1 | 2 |
| 76 | Whooping cough | 1 | . | . | . | . | 1 | 4 |
| 77 | Scombroid food poisoning | 1 | . | . | . | . | 1 | 1 |
| 78 | URTI | 4 | 3 | 1 | . | 2 | 5 | 8 |
| 79 | Myasthenia gravis | 1 | 1 | 1 | 1 | . | 1 | 1 |
| 80 | Localized edema | . | . | . | . | . | . | . |
| 81 | Chagas | . | . | . | . | . | . | . |
| 82 | Tuberculosis | 1 | 1 | 1 | 1 | 2 | 7 | . |
| 83 | Pulmonary neoplasm | 1 | 1 | 1 | 2 | . | 1 | 1 |
| 84 | Atrial fibrillation | 1 | 2 | . | . | . | 2 | 3 |
| 85 | Croup | 1 | 2 | 1 | . | 1 | 1 | . |
| 86 | PSVT | . | . | . | . | . | 2 | . |
| 87 | Bronchitis | 8 | 8 | 4 | 4 | . | 2 | 4 |
| 88 | Panic attack | 1 | 1 | 1 | . | . | 1 | 2 |
| 89 | Viral pharyngitis | 1 | 1 | 2 | 2 | . | 1 | 8 |
| 90 | Cluster headache | 2 | 1 | 1 | 1 | 1 | 3 | . |
| 91 | Anemia | 4 | 5 | 2 | 2 | 9 | 5 | 4 |
| 92 | Bronchiectasis | 7 | . | . | . | . | 7 | . |
| 93 | Bronchiolitis | . | . | 1 | 1 | . | 1 | 1 |
| 94 | Tuberculosis | 1 | 2 | 2 | 2 | 1 | 5 | . |
| 95 | Acute laryngitis | 2 | 3 | 6 | 6 | . | 3 | 2 |
| 96 | PSVT | . | . | . | . | . | 3 | 8 |
| 97 | Acute rhinosinusitis | 1 | 1 | 1 | . | . | 1 | 4 |
| 98 | Pancreatic neoplasm | 9 | 2 | 2 | . | . | 4 | 3 |
| 99 | Myasthenia gravis | 1 | 1 | 1 | . | 1 | 1 | 1 |
| 100 | Croup | 1 | 4 | 5 | . | . | 3 | 1 |
| 101 | Localized edema | . | . | . | . | . | . | . |
| 102 | Acute otitis media | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 103 | Pulmonary neoplasm | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 104 | GERD | 1 | 1 | 2 | 1 | 1 | 1 | 6 |
| 105 | Pulmonary neoplasm | 1 | 1 | 1 | 1 | 2 | 1 | 1 |
| 106 | Pneumonia | 1 | 1 | 1 | 1 | 1 | 3 | . |
| 107 | Bronchitis | 2 | 3 | 1 | 1 | . | 1 | 1 |
| 108 | Bronchiolitis | 5 | 1 | - | 3 | . | 1 | 1 |
| — | **top1%/top10% (n varies)** | 58/81 | 52/74 | 52/68 | 43/62 | 32/47 | 49/90 | 29/65 |
