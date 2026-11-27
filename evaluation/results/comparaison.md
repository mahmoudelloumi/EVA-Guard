| variante           |   épisodes | système                        |   TP |   FP |   FN |   TN |   Precision |   Recall |    F1 |   FPR |   délai moyen (s) |
|:-------------------|-----------:|:-------------------------------|-----:|-----:|-----:|-----:|------------:|---------:|------:|------:|------------------:|
| zscore (référence) |         79 | B1 : ML seul                   |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               8.9 |
| zscore (référence) |         79 | B2 : ML + LLM/RAG              |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               9.2 |
| zscore (référence) |         79 | EVA-Guard : + agents + preuves |   37 |    2 |    0 |   40 |       0.949 |    1     | 0.974 | 0.048 |              34   |
| isolation-forest   |         79 | B1 : ML seul                   |   26 |    7 |   11 |   35 |       0.788 |    0.703 | 0.743 | 0.167 |              37.1 |
| isolation-forest   |         79 | B2 : ML + LLM/RAG              |   26 |    7 |   11 |   35 |       0.788 |    0.703 | 0.743 | 0.167 |              37.1 |
| isolation-forest   |         79 | EVA-Guard : + agents + preuves |   20 |    0 |   17 |   42 |       1     |    0.541 | 0.702 | 0     |              53.4 |
| k = 2              |         79 | B1 : ML seul                   |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               8.9 |
| k = 2              |         79 | B2 : ML + LLM/RAG              |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               9.2 |
| k = 2              |         79 | EVA-Guard : + agents + preuves |   37 |    7 |    0 |   35 |       0.841 |    1     | 0.914 | 0.167 |              30.3 |
| k = 4              |         79 | B1 : ML seul                   |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               8.9 |
| k = 4              |         79 | B2 : ML + LLM/RAG              |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               9.2 |
| k = 4              |         79 | EVA-Guard : + agents + preuves |   32 |    0 |    5 |   42 |       1     |    0.865 | 0.928 | 0     |              50.1 |
| sans persistance   |         79 | B1 : ML seul                   |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               8.9 |
| sans persistance   |         79 | B2 : ML + LLM/RAG              |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               9.2 |
| sans persistance   |         79 | EVA-Guard : + agents + preuves |   37 |    7 |    0 |   35 |       0.841 |    1     | 0.914 | 0.167 |              20.8 |
| sans P2P           |         79 | B1 : ML seul                   |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               8.9 |
| sans P2P           |         79 | B2 : ML + LLM/RAG              |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               9.2 |
| sans P2P           |         79 | EVA-Guard : + agents + preuves |    1 |    0 |   36 |   42 |       1     |    0.027 | 0.053 | 0     |             106.9 |
| sans CHAIN         |         79 | B1 : ML seul                   |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               8.9 |
| sans CHAIN         |         79 | B2 : ML + LLM/RAG              |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               9.2 |
| sans CHAIN         |         79 | EVA-Guard : + agents + preuves |   23 |    2 |   14 |   40 |       0.92  |    0.622 | 0.742 | 0.048 |              22.4 |
| sans SYS           |         79 | B1 : ML seul                   |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               8.9 |
| sans SYS           |         79 | B2 : ML + LLM/RAG              |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               9.2 |
| sans SYS           |         79 | EVA-Guard : + agents + preuves |   32 |    2 |    5 |   40 |       0.941 |    0.865 | 0.901 | 0.048 |              45.4 |
| sans RPC           |         79 | B1 : ML seul                   |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               8.9 |
| sans RPC           |         79 | B2 : ML + LLM/RAG              |   37 |   37 |    0 |    5 |       0.5   |    1     | 0.667 | 0.881 |               9.2 |
| sans RPC           |         79 | EVA-Guard : + agents + preuves |   37 |    0 |    0 |   42 |       1     |    1     | 1     | 0     |              35.9 |