| variante           |   épisodes | système                        |   TP |   FP |   FN |   TN |   Precision |   Recall |    F1 |   FPR |   délai moyen (s) |
|:-------------------|-----------:|:-------------------------------|-----:|-----:|-----:|-----:|------------:|---------:|------:|------:|------------------:|
| zscore (référence) |         11 | B1 : ML seul                   |    7 |    4 |    0 |    0 |       0.636 |    1     | 0.778 |     1 |               8.6 |
| zscore (référence) |         11 | B2 : ML + LLM/RAG              |    7 |    4 |    0 |    0 |       0.636 |    1     | 0.778 |     1 |               8.6 |
| zscore (référence) |         11 | EVA-Guard : + agents + preuves |    7 |    0 |    0 |    4 |       1     |    1     | 1     |     0 |              31.4 |
| isolation-forest   |         11 | B1 : ML seul                   |    7 |    0 |    0 |    4 |       1     |    1     | 1     |     0 |              22.8 |
| isolation-forest   |         11 | B2 : ML + LLM/RAG              |    7 |    0 |    0 |    4 |       1     |    1     | 1     |     0 |              22.8 |
| isolation-forest   |         11 | EVA-Guard : + agents + preuves |    7 |    0 |    0 |    4 |       1     |    1     | 1     |     0 |              31.4 |
| k = 2              |         11 | B1 : ML seul                   |    7 |    4 |    0 |    0 |       0.636 |    1     | 0.778 |     1 |               8.6 |
| k = 2              |         11 | B2 : ML + LLM/RAG              |    7 |    4 |    0 |    0 |       0.636 |    1     | 0.778 |     1 |               8.6 |
| k = 2              |         11 | EVA-Guard : + agents + preuves |    7 |    0 |    0 |    4 |       1     |    1     | 1     |     0 |              30   |
| k = 4              |         11 | B1 : ML seul                   |    7 |    4 |    0 |    0 |       0.636 |    1     | 0.778 |     1 |               8.6 |
| k = 4              |         11 | B2 : ML + LLM/RAG              |    7 |    4 |    0 |    0 |       0.636 |    1     | 0.778 |     1 |               8.6 |
| k = 4              |         11 | EVA-Guard : + agents + preuves |    6 |    0 |    1 |    4 |       1     |    0.857 | 0.923 |     0 |              52.3 |
| sans persistance   |         11 | B1 : ML seul                   |    7 |    4 |    0 |    0 |       0.636 |    1     | 0.778 |     1 |               8.6 |
| sans persistance   |         11 | B2 : ML + LLM/RAG              |    7 |    4 |    0 |    0 |       0.636 |    1     | 0.778 |     1 |               8.6 |
| sans persistance   |         11 | EVA-Guard : + agents + preuves |    7 |    0 |    0 |    4 |       1     |    1     | 1     |     0 |              21.4 |
| sans P2P           |         11 | B1 : ML seul                   |    7 |    4 |    0 |    0 |       0.636 |    1     | 0.778 |     1 |               8.6 |
| sans P2P           |         11 | B2 : ML + LLM/RAG              |    7 |    4 |    0 |    0 |       0.636 |    1     | 0.778 |     1 |               8.6 |
| sans P2P           |         11 | EVA-Guard : + agents + preuves |    0 |    0 |    7 |    4 |       0     |    0     | 0     |     0 |             nan   |
| sans CHAIN         |         11 | B1 : ML seul                   |    7 |    4 |    0 |    0 |       0.636 |    1     | 0.778 |     1 |               8.6 |
| sans CHAIN         |         11 | B2 : ML + LLM/RAG              |    7 |    4 |    0 |    0 |       0.636 |    1     | 0.778 |     1 |               8.6 |
| sans CHAIN         |         11 | EVA-Guard : + agents + preuves |    5 |    0 |    2 |    4 |       1     |    0.714 | 0.833 |     0 |              19.1 |
| sans SYS           |         11 | B1 : ML seul                   |    7 |    4 |    0 |    0 |       0.636 |    1     | 0.778 |     1 |               8.6 |
| sans SYS           |         11 | B2 : ML + LLM/RAG              |    7 |    4 |    0 |    0 |       0.636 |    1     | 0.778 |     1 |               8.6 |
| sans SYS           |         11 | EVA-Guard : + agents + preuves |    6 |    0 |    1 |    4 |       1     |    0.857 | 0.923 |     0 |              50.7 |
| sans RPC           |         11 | B1 : ML seul                   |    7 |    4 |    0 |    0 |       0.636 |    1     | 0.778 |     1 |               8.6 |
| sans RPC           |         11 | B2 : ML + LLM/RAG              |    7 |    4 |    0 |    0 |       0.636 |    1     | 0.778 |     1 |               8.6 |
| sans RPC           |         11 | EVA-Guard : + agents + preuves |    7 |    0 |    0 |    4 |       1     |    1     | 1     |     0 |              31.4 |