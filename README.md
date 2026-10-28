# Methodischer Ansatz zur quantitativen Bewertung von IKT-Risiken unter Nutzung von Reliability Block Diagrams - Demonstrator

Der Demonstrator bewertet IKT-Risiken von technischen Komponenten über Prozessschritte bis zum Businessobjekt. Die Anwendung wurde mit Python und Streamlit umgesetzt.

Autor: Udo Schmidt

## Lokal starten

```bash
python -m venv .venv
source .venv/bin/activate
# Windows: .venv\Scripts\activate

pip install -r requirements.txt
streamlit run app.py
```

## Tests

```bash
pip install -r requirements-dev.txt
pytest -q
```

## Docker lokal

```bash
docker build -t ikt-rbd-demonstrator .
docker run --rm -p 8501:8501 -v rbd-data:/app/data ikt-rbd-demonstrator
```

Alternativ:

```bash
docker compose up --build
```

Danach ist der Demonstrator unter `http://localhost:8501` erreichbar.
Die gespeicherten Projekte liegen im Docker-Volume `rbd-data`.