# UM lab2 - Turniej Wine

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python benchmark.py --smoke --out smoke_results
python benchmark.py --jobs 4
python create_report.py
```
