# Medical Record Front Page Diagnostic Evidence Consistency Checker

## Project Overview

The Medical Record Front Page Diagnostic Evidence Consistency Checker compares primary diagnoses on medical record front pages against progress note text, enumerating suspicious cases where "a diagnosis is recorded on the front page but no supporting evidence is found in the progress notes within 7 days", and outputs a ledger-style checklist for the medical record department and medical affairs department to verify and correct. This prevents insurance denials due to "diagnosis without evidence".

**Key Features**:
- Pure rule engine with no LLM hallucination risk
- Supports both CLI and Web interfaces
- Built-in 100+ ICD diagnosis keyword mappings
- Standard Ledger format output for easy printing and archiving

## Tech Stack

- Python 3.10+
- pandas + jieba (data processing and Chinese word segmentation)
- Click (CLI interface)
- Flask (Web service)

## Installation

```bash
pip install -e .
```

## Usage

### CLI Mode

```bash
# Check a batch of data
python -m src.cli check data/sample_frontpage.csv data/sample_progress_notes.csv --format table

# Output CSV format
python -m src.cli check data/sample_frontpage.csv data/sample_progress_notes.csv --format csv -o results.csv
```

### Web Mode

```bash
python -m src.cli serve --port 5000
```

Then open http://localhost:5000 in your browser, upload the front page file and progress notes file.

## Data Format

### Medical Record Front Page (CSV/JSON)

| Field | Description |
|-------|-------------|
| patient_id | Patient ID |
| hospital_id | Hospitalization ID |
| admit_date | Admission date |
| discharge_date | Discharge date |
| main_diagnosis | Primary diagnosis (with ICD code, e.g., "Acute Appendicitis K35.9") |
| other_diagnoses | Other diagnoses (JSON array format) |

### Progress Notes (CSV/JSON)

| Field | Description |
|-------|-------------|
| patient_id | Patient ID |
| hospital_id | Hospitalization ID |
| record_date | Record date |
| note_type | Record type (FIRST/DAILY/SUPERVISOR) |
| paragraphs | Paragraph text (JSON array) |

## Interpreting Results

Each ledger output row contains:

- **Patient ID / Hospitalization ID**: Patient identification
- **Admission Date**: Confirm time window
- **Primary Diagnosis**: Diagnosis recorded on front page
- **Verdict**: Evidence found / Suspicious - no evidence / Non-diagnosis - skipped
- **Matched Keywords**: Keywords matched in progress notes
- **Progress Note Date**: Matched progress note date
- **Review Suggestion**: Specific direction for manual review

## Project Structure

```
front-page-consistency-checker/
├── src/                  # Source code
│   ├── models.py         # Data models
│   ├── extractor.py      # Primary diagnosis parser
│   ├── keyword_map.py    # Keyword mappings
│   ├── searcher.py       # Progress note search
│   ├── engine.py         # Consistency check engine
│   ├── formatter.py      # Ledger formatter
│   ├── cli.py            # CLI interface
│   └── web.py            # Flask Web
├── data/                 # Sample data
│   ├── sample_frontpage.csv
│   ├── sample_progress_notes.csv
│   ├── sample_dataset.json
│   └── keyword_map.json  # Extensible keyword mappings
├── templates/            # Web templates
├── static/               # Static resources
├── tests/                # Unit tests
└── README.md
```

## Detailed User Manual

### 1. CLI Usage

#### Basic Check
```bash
# Check data (table output)
python -m src.cli check data/sample_frontpage.csv data/sample_progress_notes.csv

# Specify output format (csv/json/table)
python -m src.cli check data/sample_frontpage.csv data/sample_progress_notes.csv --format csv -o results.csv

# Set time window (default 7 days)
python -m src.cli check data/sample_frontpage.csv data/sample_progress_notes.csv --time-window 14

# Check primary diagnosis + other diagnoses
python -m src.cli check data/sample_frontpage.csv data/sample_progress_notes.csv --all-diagnoses
```

#### Start Web Service
```bash
python -m src.cli serve --port 5000
```

### 2. Web Usage

1. Open http://localhost:5000
2. Upload front page file (CSV or JSON format)
3. Upload progress notes file
4. Set time window (default 7 days)
5. Click "Start Check" or "API Mode"
6. View results, can export to CSV

#### Historical Record Query
- At the bottom of the Web page, you can query historical check records by patient ID or date range
- Supports CSV export

### 3. Data Format Details

#### Medical Record Front Page (CSV format)
```csv
patient_id,hospital_id,admit_date,discharge_date,main_diagnosis,other_diagnoses
P001,H001,2024-01-01,2024-01-05,"Acute Appendicitis K35.9","[""Simple Appendicitis"",""Acute Suppurative Appendicitis""]"
P002,H002,2024-01-02,2024-01-08,"Acute Gastritis K29.1","[""Chronic Superficial Gastritis""]"
```

#### Progress Notes (CSV format)
```csv
patient_id,hospital_id,record_date,note_type,paragraphs,paragraph_types
P001,H001,2024-01-01,FIRST,"[""Patient admitted with 2 hours of转移性右下腹痛..."",""Emergency appendectomy performed after admission...""]","[""CURRENT"",""CURRENT""]"
P002,H002,2024-01-02,DAILY,"[""Today's ward round, patient complains of upper abdominal discomfort...""]","[""CURRENT""]"
```

Note:
- `paragraph_types` is optional, used to mark whether a paragraph is "current history" (CURRENT) or "past history" (HISTORY)
- Keywords in past history paragraphs are not counted as diagnostic evidence

#### JSON Format Example
```json
// Front page
{
  "patient_id": "P001",
  "hospital_id": "H001",
  "admit_date": "2024-01-01",
  "discharge_date": "2024-01-05",
  "main_diagnosis": "Acute Appendicitis K35.9",
  "other_diagnoses": ["Simple Appendicitis"]
}

// Progress notes
{
  "patient_id": "P001",
  "hospital_id": "H001",
  "record_date": "2024-01-01",
  "note_type": "FIRST",
  "paragraphs": ["Patient admitted with 2 hours of right lower abdominal pain...", "Emergency appendectomy performed after admission..."],
  "paragraph_types": ["CURRENT", "CURRENT"]
}
```

### 4. Keyword Mapping Extension

The tool comes with keyword mappings for 117 ICD codes, covering 17 system classifications.

#### Custom Extended Keyword Mapping

Edit the `data/keyword_map.json` file:
```json
{
  "meta": {
    "version": "1.0",
    "description": "Diagnosis Keyword Mapping Table - Can be extended by users",
    "last_updated": "2026-04-18"
  },
  "diagnoses": {
    "K35.0": {
      "name": "Acute Appendicitis",
      "keywords": ["Acute", "Appendicitis", "Right Lower Abdomen", "McBurney's Point", "Peritoneal Irritation", "Tenderness", "Rebound Tenderness"],
      "system": "Digestive System"
    }
    // Add more diagnoses...
  }
}
```

#### Load External Mappings via Code
```python
from src.keyword_map import load_keyword_map, get_keywords_for_diagnosis

# Load external mapping file
external_map = load_keyword_map("data/keyword_map.json")
if external_map:
    print("Successfully loaded custom keyword mapping")
```

### 5. Verdict Logic Explanation

1. **Z-code Skip**: When the primary diagnosis is a Z-code (such as "other follow-up examination"), it is marked as "Non-diagnosis - skipped"
2. **Keyword Search**: Front page primary diagnosis → Query keyword mapping → Search within 7 days of progress notes
3. **Past History Filter**: Only keyword matches in CURRENT paragraphs are counted as evidence
4. **Verdict Results**:
   - Found ≥1 keyword → Evidence found
   - Not found → Suspicious - no evidence

### 6. FAQ

**Q: Why are some diagnoses marked as "Non-diagnosis - skipped"?**
A: When the primary diagnosis is a Z-code (such as "other follow-up examination", "no positive findings", etc.), keyword-based progress note evidence checking is not applicable, so it is normally skipped.

**Q: How to handle data with only ICD codes but no diagnosis names?**
A: The system supports pure ICD code format (such as "K35.9") and will automatically look up corresponding keywords via the ICD code.

**Q: Will "past history" paragraphs in progress notes be counted as evidence?**
A: No. The system filters out HISTORY-type paragraphs to avoid misusing past medical history as evidence for the current hospitalization's diagnosis.

**Q: How to extend keyword mappings?**
A: Edit the `data/keyword_map.json` file to add new ICD codes and keywords. You can also call the `load_keyword_map()` function to load external mapping files.

### 7. Docker Deployment

#### Build Image with Dockerfile
```bash
docker build -t front-page-consistency-checker .
```

#### Run with docker-compose
```bash
# Start service
docker-compose up -d

# View logs
docker-compose logs -f

# Stop service
docker-compose down
```

#### Run Container Directly
```bash
# Run container (port 5000)
docker run -d -p 5000:5000 -v $(pwd)/data:/app/data front-page-consistency-checker
```

In Docker environment, the data directory is mounted via `./data:/app/data` for easy file upload and export.

## Applicable Scenarios

- Medical record department front page quality control
- Medical affairs department insurance denial prevention
- Hospital accreditation materials preparation
- Self-inspection for unannounced inspections

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
