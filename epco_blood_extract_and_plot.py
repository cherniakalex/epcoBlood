# epco_blood_extract_and_plot.py
# Reads Sheba PDF lab reports, extracts selected parameters, builds a table,
# and creates a single PNG with one plot per parameter (value + min/max ranges).

import os
import re
import math
import datetime as dt
from pathlib import Path
from typing import Dict, List, Tuple, Optional

import pdfplumber
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
from matplotlib.dates import DateFormatter

# --- CONFIG ---------------------------------------------------------------

# 1) Folder with your PDFs (change if needed)
PDF_DIR = r"C:\Projects\epco_blood\pdf_sheba"

# 2) Output files will be written next to this script
OUT_DIR = Path(__file__).parent

# 3) Parameters to extract (target name -> list of label patterns found in PDFs)
#    Regexes are matched at the start of a line; keep them specific.
NAME_PATTERNS: Dict[str, List[str]] = {
    "WBC": [r"WBC"],
    "RBC": [r"RBC"],
    "HGB": [r"HGB"],
    "HCT": [r"HCT"],
    "PCT": [r"PCT"],
    "NEUTRO%": [r"NEUTRO%"],
    "LYMPHO%": [r"LYMPHO%"],
    "Nucleated RBC": [r"Nucleated RBC(?:\s|$)"],  # non-abs
    "NEUTRO abs": [r"NEUTRO abs\.?"],             # abs
    "LYMPHO abs": [r"LYMPHO abs\.?"],
    "Creatinine": [r"Creatinine -Blood"],
    "Protein total": [r"Protein -Blood, total"],
    "Albumin": [r"Albumin -Blood"],
    "CRP": [r"CRP"],
    "LDH": [r"LDH -Blood"],
}

# 4) Filename date pattern, e.g. Blood_2025_08_12.pdf
FILENAME_DATE_RE = re.compile(r"(\d{4})_(\d{2})_(\d{2})")

# --- REGEX HELPERS --------------------------------------------------------

# General line pattern in these PDFs is something like:
# "<Name>  <value> [H|L]?  <units>  <min> - <max>"
# Sometimes the H/L flag appears, sometimes not. Units can contain slashes/symbols.
VALUE_RANGE_RE_TEMPLATE = r"""(?xi)
^ \s* {name} \s+                # test name at start of line
(?P<val> [<>]?\d+(?:\.\d+)?)    # numeric value (allow leading < or >)
(?: \s+ [HL] )?                 # optional high/low flag
\s+ (?P<units> [^0-9\n\r]+? )   # units (greedy until numbers of the range)
\s+ (?P<min> [<>]?\d+(?:\.\d+)?) \s* - \s* (?P<max> [<>]?\d+(?:\.\d+)?) \b
"""

# For rare cases where units spill oddly, we’ll also try a simpler fallback:
VALUE_RANGE_FALLBACK_RE_TEMPLATE = r"""(?xi)
^ \s* {name} \s+ (?P<val> [<>]?\d+(?:\.\d+)?)
.*? (?P<min> [<>]?\d+(?:\.\d+)?) \s* - \s* (?P<max> [<>]?\d+(?:\.\d+)?)
"""

# --- PDF PARSING ----------------------------------------------------------

def read_pdf_text(path: Path) -> str:
    """Concatenate text from all pages using pdfplumber."""
    with pdfplumber.open(str(path)) as pdf:
        pages = []
        for p in pdf.pages:
            txt = p.extract_text() or ""
            pages.append(txt)
        return "\n".join(pages)

def parse_date_from_filename(fname: str) -> dt.date:
    m = FILENAME_DATE_RE.search(fname)
    if not m:
        raise ValueError(f"Cannot parse date from filename: {fname}")
    y, mo, d = map(int, m.groups())
    return dt.date(y, mo, d)

def coerce_num(s: str) -> Optional[float]:
    """Convert strings like '<0.20' to a usable float; keep sign by stripping '<'/'>'."""
    if s is None:
        return None
    s = s.strip()
    s = s.lstrip("<>").strip()
    try:
        return float(s)
    except ValueError:
        return None

def find_first_match(text: str, raw_name_pat: str) -> Optional[Tuple[float, float, float, str]]:
    """
    Find first occurrence of a parameter:
    returns (value, min, max, units) or None.
    """
    # Try the strict pattern first
    strict = re.compile(VALUE_RANGE_RE_TEMPLATE.format(name=raw_name_pat), re.MULTILINE)
    m = strict.search(text)
    if not m:
        # Fallback looser pattern
        fallback = re.compile(VALUE_RANGE_FALLBACK_RE_TEMPLATE.format(name=raw_name_pat), re.MULTILINE | re.DOTALL)
        m = fallback.search(text)
        if not m:
            return None

    val = coerce_num(m.group("val"))
    vmin = coerce_num(m.group("min"))
    vmax = coerce_num(m.group("max"))
    units = m.groupdict().get("units", "").strip()
    return (val, vmin, vmax, units)

def extract_from_pdf(text: str) -> Dict[str, Dict[str, Optional[float]]]:
    """
    For all target parameters, try each label pattern until a match is found.
    Returns: {param: {'value': float|None, 'min': float|None, 'max': float|None, 'units': str}}
    """
    out: Dict[str, Dict[str, Optional[float]]] = {}
    for tgt, pat_list in NAME_PATTERNS.items():
        found = None
        for rawpat in pat_list:
            res = find_first_match(text, rawpat)
            if res:
                found = res
                break
        if found:
            v, vmin, vmax, units = found
            out[tgt] = {"value": v, "min": vmin, "max": vmax, "units": units}
        else:
            out[tgt] = {"value": None, "min": None, "max": None, "units": ""}
    return out

# --- MAIN PIPELINE --------------------------------------------------------

def main():
    pdf_dir = Path(PDF_DIR)
    if not pdf_dir.exists():
        raise SystemExit(f"PDF directory not found: {pdf_dir}")

    pdf_files = sorted(pdf_dir.glob("Blood_*.pdf"))
    if not pdf_files:
        raise SystemExit(f"No PDF files found in {pdf_dir}")

    # Collect per-date records
    records: List[Dict] = []
    units_by_param: Dict[str, str] = {}

    for f in pdf_files:
        date = parse_date_from_filename(f.name)
        text = read_pdf_text(f)
        data = extract_from_pdf(text)

        row = {"Date": date}
        for param, d in data.items():
            row[param] = d["value"]
            row[f"{param}__min"] = d["min"]
            row[f"{param}__max"] = d["max"]
            if d["units"]:
                units_by_param[param] = d["units"]

        records.append(row)

    # Build DataFrame
    df = pd.DataFrame(records).set_index("Date").sort_index()

    # Build a clean “values only” table with just the requested parameters
    ordered_params = list(NAME_PATTERNS.keys())
    values_df = df[ordered_params].copy()

    # Save table
    start_s = df.index.min().strftime("%m-%d")
    end_s = df.index.max().strftime("%m-%d")
    table_title = f"Requested Parameters ({start_s} to {end_s})"
    csv_path = OUT_DIR / f"labs_{df.index.min():%Y%m%d}_{df.index.max():%Y%m%d}.csv"
    xlsx_path = OUT_DIR / f"labs_{df.index.min():%Y%m%d}_{df.index.max():%Y%m%d}.xlsx"
    values_df.to_csv(csv_path, float_format="%.2f")
    with pd.ExcelWriter(xlsx_path, engine="xlsxwriter") as writer:
        values_df.to_excel(writer, sheet_name="Parameters")

    # --- Plotting: one subplot per parameter ------------------------------
    # Grid size: up to 4 columns for readability
    n = len(ordered_params)
    ncols = 4
    nrows = math.ceil(n / ncols)

    fig, axes = plt.subplots(nrows=nrows, ncols=ncols, figsize=(ncols * 4.5, nrows * 3.5), squeeze=False)
    fig.suptitle(table_title, fontsize=14)

    dates = pd.to_datetime(values_df.index)
    xfmt = DateFormatter("%m-%d")

    for i, param in enumerate(ordered_params):
        r, c = divmod(i, ncols)
        ax = axes[r][c]

        y = values_df[param]
        # Min/Max per date
        ymin = df[f"{param}__min"]
        ymax = df[f"{param}__max"]

        # Plot param
        ax.plot(dates, y, marker="o", linewidth=1.5)
        # Plot min/max dashed lines (if present)
        if ymin.notna().any():
            ax.plot(dates, ymin, linestyle="--", linewidth=1.0)
        if ymax.notna().any():
            ax.plot(dates, ymax, linestyle="--", linewidth=1.0)

        # Annotate values above points
        for xd, yd in zip(dates, y):
            if pd.notna(yd):
                ax.annotate(f"{yd:.2f}", (xd, yd), textcoords="offset points", xytext=(0, 6), ha="center", fontsize=8)

        ax.set_title(f"{param} {('[' + units_by_param.get(param, '').strip() + ']') if units_by_param.get(param) else ''}", fontsize=10)
        ax.xaxis.set_major_formatter(xfmt)
        ax.xaxis.set_major_locator(MaxNLocator(integer=False, prune=None))
        ax.grid(True, linewidth=0.4, alpha=0.6)
        ax.tick_params(axis='x', labelrotation=0)
        ax.set_xlabel("Date (MM-DD)")
        ax.set_ylabel("Value")

    # Hide any unused axes
    for j in range(n, nrows * ncols):
        r, c = divmod(j, ncols)
        axes[r][c].axis("off")

    plt.tight_layout(rect=[0, 0, 1, 0.97])

    img_path = OUT_DIR / f"labs_{df.index.min():%Y%m%d}_{df.index.max():%Y%m%d}.png"
    fig.savefig(img_path, dpi=200)
    print(f"Saved table: {csv_path}")
    print(f"Saved Excel: {xlsx_path}")
    print(f"Saved plot image: {img_path}")

if __name__ == "__main__":
    main()
