| variante           |   épisodes | système                        |   TP |   FP |   FN |   TN |   Precision |   Recall |    F1 |   FPR |   délai moyen (s) |
|:-------------------|-----------:|:-------------------------------|-----:|-----:|-----:|-----:|------------:|---------:|------:|------:|------------------:|
| zscore (référence) |         79 | B1 : ML seul                   |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               8.9 |
| zscore (référence) |         79 | B2 : ML + LLM/RAG              |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               8.9 |
| zscore (référence) |         79 | EVA-Guard : + agents + preuves |   37 |    0 |    0 |   42 |       1     |    1     | 1     | 0     |              42.4 |
| isolation-forest   |         79 | B1 : ML seul                   |   26 |    7 |   11 |   35 |       0.788 |    0.703 | 0.743 | 0.167 |              37.1 |
| isolation-forest   |         79 | B2 : ML + LLM/RAG              |   26 |    7 |   11 |   35 |       0.788 |    0.703 | 0.743 | 0.167 |              37.1 |
| isolation-forest   |         79 | EVA-Guard : + agents + preuves |   21 |    0 |   16 |   42 |       1     |    0.568 | 0.724 | 0     |              51.1 |
| k = 2              |         79 | B1 : ML seul                   |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               8.9 |
| k = 2              |         79 | B2 : ML + LLM/RAG              |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               8.9 |
| k = 2              |         79 | EVA-Guard : + agents + preuves |   37 |    0 |    0 |   42 |       1     |    1     | 1     | 0     |              35.4 |
| k = 4              |         79 | B1 : ML seul                   |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               8.9 |
| k = 4              |         79 | B2 : ML + LLM/RAG              |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               8.9 |
| k = 4              |         79 | EVA-Guard : + agents + preuves |   30 |    0 |    7 |   42 |       1     |    0.811 | 0.896 | 0     |              71.3 |
| sans persistance   |         79 | B1 : ML seul                   |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               8.9 |
| sans persistance   |         79 | B2 : ML + LLM/RAG              |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               8.9 |
| sans persistance   |         79 | EVA-Guard : + agents + preuves |   37 |    1 |    0 |   41 |       0.974 |    1     | 0.987 | 0.024 |              27.6 |
| sans P2P           |         79 | B1 : ML seul                   |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               8.9 |
| sans P2P           |         79 | B2 : ML + LLM/RAG              |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               8.9 |
| sans P2P           |         79 | EVA-Guard : + agents + preuves |    1 |    0 |   36 |   42 |       1     |    0.027 | 0.053 | 0     |             106.9 |
| sans CHAIN         |         79 | B1 : ML seul                   |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               8.9 |
| sans CHAIN         |         79 | B2 : ML + LLM/RAG              |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               8.9 |
| sans CHAIN         |         79 | EVA-Guard : + agents + preuves |   24 |    0 |   13 |   42 |       1     |    0.649 | 0.787 | 0     |              28.4 |
| sans SYS           |         79 | B1 : ML seul                   |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               8.9 |
| sans SYS           |         79 | B2 : ML + LLM/RAG              |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               8.9 |
| sans SYS           |         79 | EVA-Guard : + agents + preuves |   31 |    0 |    6 |   42 |       1     |    0.838 | 0.912 | 0     |              49.8 |
| sans RPC           |         79 | B1 : ML seul                   |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               8.9 |
| sans RPC           |         79 | B2 : ML + LLM/RAG              |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               8.9 |
| sans RPC           |         79 | EVA-Guard : + agents + preuves |   37 |    0 |    0 |   42 |       1     |    1     | 1     | 0     |              44   |
| sans RAG           |         79 | B1 : ML seul                   |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               8.9 |
| sans RAG           |         79 | B2 : ML + LLM/RAG              |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               8.9 |
| sans RAG           |         79 | EVA-Guard : + agents + preuves |   26 |    0 |   11 |   42 |       1     |    0.703 | 0.825 | 0     |              40.4 |