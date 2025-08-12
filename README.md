# epcoBlood

Python utility to **extract** and **visualize** key blood test parameters from **Sheba Medical Center** PDF lab reports.  
Builds a **date-indexed table** (CSV/Excel) and a **multi-plot PNG** showing one chart per parameter with value labels and dashed **min/max** reference lines—ideal for tracking Epcoritamab (Epco) treatment progress over time.

## Features
- Reads all `Blood_YYYY_MM_DD.pdf` files from a folder.
- Extracts values **and** reference ranges (min/max) for:
  WBC, RBC, HGB, HCT, PCT, NEUTRO%, LYMPHO%, Nucleated RBC, NEUTRO abs, LYMPHO abs, Creatinine, Protein total, Albumin, CRP, LDH.
- Produces a **date-indexed table** (CSV + Excel).
- Generates a **single PNG** with one subplot per parameter:
  - X-axis = date (**MM-DD**)
  - Y-axis = measured value
  - Numeric value label above each point
  - Dashed min/max lines per parameter

## Quick Start

1. **Install**  
   Create and activate a virtual environment (recommended), then install dependencies:
    python -m venv venv

    Windows:
    venv\Scripts\activate

    macOS/Linux:
    source venv/bin/activate

    pip install -U pip
    pip install pdfplumber pandas matplotlib
    
2. **Repo layout**  
Your project should be organized like this:
epcoBlood/
├─ epco_blood_extract_and_plot.py
├─ pdf_sheba/ # put your Blood_YYYY_MM_DD.pdf files here
│ ├─ Blood_2025_08_08.pdf
│ ├─ Blood_2025_08_09.pdf
│ └─ ...
├─ .gitignore
└─ README.md


3. **Configure input folder**  
Open `epco_blood_extract_and_plot.py` and set:
PDF_DIR = r"C:\Projects\epco_blood\pdf_sheba" # adjust to your local path

4. **Run**  
From your project folder:
python epco_blood_extract_and_plot.py

5. **Outputs**  
The script saves the following next to the script:
- `labs_YYYYMMDD_YYYYMMDD.csv` — table of values (rows = dates, cols = parameters)
- `labs_YYYYMMDD_YYYYMMDD.xlsx` — same table in Excel
- `labs_YYYYMMDD_YYYYMMDD.png` — multi-plot image (one plot per parameter)