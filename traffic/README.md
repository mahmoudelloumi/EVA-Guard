# traffic — Générateur de trafic normal (semaine 5)

Il simule les utilisateurs normaux :
- **transactions** : petits transferts entre les comptes `traffic` (70 % envoyées à un nœud honnête,
  elles arrivent à la victime par P2P ; 30 % envoyées à la victime via le proxy RPC) ;
- **lectures RPC** sur la victime : solde, dernier bloc, logs…

Le rythme change tout le temps (une vague de 10 min + du hasard).
Sinon, la baseline « normale » serait trop régulière, et le ML trop facile à tromper.

Trafic normal (sans fin) :

```bash
.venv\Scripts\python traffic\generator.py
```

Pic de transactions légitimes pendant 2 min (anomalie bénigne, comptes 3 et 4) :

```bash
.venv\Scripts\python traffic\generator.py --tx-rate 10 --rpc-rate 0 --accounts 3,4 --duration 120
```
