# Methodischer Ansatz zur quantitativen Bewertung von IKT-Risiken unter Nutzung von Reliability Block Diagrams – Demonstrator

Der Demonstrator bewertet IKT-Risiken von technischen Komponenten über Prozessschritte bis zum Businessobjekt.
Die Anwendung wurde mit Python und Streamlit umgesetzt.

**Autor:** Udo Schmidt

## 1. Lokaler Start unter Windows

### Variante A: PowerShell

```powershell
# Virtuelle Python-Umgebung erstellen
py -m venv .venv

# Virtuelle Umgebung aktivieren
.\.venv\Scripts\Activate.ps1

# Abhängigkeiten installieren
python -m pip install -r requirements.txt

# Anwendung starten
python -m streamlit run app.py
```

### Variante B: Eingabeaufforderung (CMD)

```bat
REM Virtuelle Python-Umgebung erstellen
py -m venv .venv

REM Virtuelle Umgebung aktivieren
.venv\Scripts\activate.bat

REM Abhängigkeiten installieren
python -m pip install -r requirements.txt

REM Anwendung starten
python -m streamlit run app.py
```

## 2. Lokaler Start unter Linux

```bash
# Virtuelle Python-Umgebung erstellen
python3 -m venv .venv

# Virtuelle Umgebung aktivieren
source .venv/bin/activate

# Abhängigkeiten installieren
python -m pip install -r requirements.txt

# Anwendung starten
python -m streamlit run app.py
```

## 3. Tests ausführen

Für die automatisierten Tests zunächst die virtuelle Umgebung aktivieren (wie oben für das jeweilige Betriebssystem beschrieben).
Anschließend sind die Befehle unter Windows und Linux identisch:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

## 4. Mit Docker starten (Windows und Linux)

Die folgenden Befehle funktionieren in PowerShell, CMD und einem Linux-Terminal, sofern Docker installiert ist und ausgeführt wird.

### Variante A: Docker-Image erstellen und Container starten

```bash
docker build -t ikt-rbd-demonstrator .
docker run --rm -p 8501:8501 -v rbd-data:/app/data ikt-rbd-demonstrator
```

- `-p 8501:8501`: Gibt den Webserver auf Port 8501 frei.
- `-v rbd-data:/app/data`: Bindet ein dauerhaftes Docker-Volume für die Projektdaten ein.
- `--rm`: Entfernt den Container nach dem Beenden, **nicht** das Docker-Volume.

### Variante B: Docker Compose

```bash
docker compose up --build
```

Zum Beenden `Strg + C` drücken. Alternativ kann die Compose-Umgebung mit `docker compose down` gestoppt und entfernt werden. **Ohne `-v` bleiben benannte Volumes dabei erhalten.**

## 5. Demonstrator öffnen

Nach dem Start ist der Demonstrator im Browser erreichbar:

**http://localhost:8501**

Zum Stoppen der lokal gestarteten Streamlit-Anwendung im Terminal `Strg + C` drücken.

Die virtuelle Python-Umgebung kann anschließend mit folgendem Befehl verlassen werden (Windows und Linux):

```bash
deactivate
```
