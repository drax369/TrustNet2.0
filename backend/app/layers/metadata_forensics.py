import os
import fitz  # PyMuPDF
import re
import calendar
from datetime import datetime, timezone
from dateutil import parser as dateparser
from PIL import Image
from PIL.ExifTags import TAGS


# ─── PDF Metadata Extraction ───────────────────────────────────────────────

def extract_pdf_metadata(file_path: str) -> dict:
    """Extract all metadata fields from a PDF file."""
    doc = fitz.open(file_path)
    raw_meta = doc.metadata
    doc.close()

    cleaned = {}
    for key, value in raw_meta.items():
        if value and str(value).strip():
            cleaned[key] = str(value).strip()

    return cleaned


# ─── Image EXIF Extraction ─────────────────────────────────────────────────

def extract_image_metadata(file_path: str) -> dict:
    """Extract EXIF metadata from image files."""
    try:
        img = Image.open(file_path)
        exif_data = img._getexif()
        if not exif_data:
            return {}
        readable = {}
        for tag_id, value in exif_data.items():
            tag = TAGS.get(tag_id, tag_id)
            readable[str(tag)] = str(value)
        return readable
    except Exception:
        return {}


# ─── Date Parsing ──────────────────────────────────────────────────────────

def parse_pdf_date(date_str: str):
    """
    Parse PDF date format: D:20210314120000+05'30'
    Returns a datetime object or None.
    """
    if not date_str:
        return None
    try:
        # Strip PDF date prefix
        clean = date_str.replace("D:", "").strip()
        # Extract just the datetime part
        clean = re.sub(r"[Z\+\-]\d{2}'\d{2}'.*$", "", clean)
        clean = re.sub(r"[Z\+\-]\d{4}$", "", clean)
        clean = clean[:14]  # YYYYMMDDHHmmss
        if len(clean) >= 8:
            return datetime.strptime(clean[:14].ljust(14, "0"), "%Y%m%d%H%M%S")
    except Exception:
        pass
    try:
        return dateparser.parse(date_str)
    except Exception:
        return None


# ─── Suspicious Pattern Checks ─────────────────────────────────────────────

def check_date_anomalies(meta: dict) -> list:
    """
    Cross-check creation vs modification dates.
    Flags documents edited much more recently than created.
    """
    flags = []

    creation_raw = meta.get("creationDate") or meta.get("CreationDate", "")
    modified_raw = meta.get("modDate") or meta.get("ModDate", "")

    creation_dt = parse_pdf_date(creation_raw)
    modified_dt = parse_pdf_date(modified_raw)

    now = datetime.now()

    if creation_dt:
        age_days = (now - creation_dt).days
        flags.append(f"Document created: {creation_dt.strftime('%d %b %Y')}")

        if age_days < 0:
            flags.append("⚠ Creation date is in the future — metadata tampering suspected")

    if modified_dt:
        flags.append(f"Last modified: {modified_dt.strftime('%d %b %Y')}")

        # If modified very recently but document claims to be old
        modified_age_days = (now - modified_dt).days
        if modified_age_days <= 30:
            flags.append(
                f"⚠ Document was modified within the last {modified_age_days} day(s) "
                f"— recent editing of a claimed-old document is suspicious"
            )

    if creation_dt and modified_dt:
        diff_days = abs((modified_dt - creation_dt).days)
        if diff_days > 0 and modified_dt > creation_dt:
            if diff_days > 365:
                flags.append(
                    f"⚠ Document modified {diff_days} days after creation "
                    f"— significant post-creation editing detected"
                )

    return flags


def check_software_anomalies(meta: dict) -> list:
    """
    Checks if the software used to create/edit the document
    is inconsistent with an official issuing authority.
    """
    flags = []
    creator = meta.get("creator", "").lower()
    producer = meta.get("producer", "").lower()
    combined = creator + " " + producer

    # Consumer tools that should NOT be used for official bank/govt documents
    consumer_tools = [
        "microsoft word", "google docs", "libreoffice",
        "canva", "photoshop", "gimp", "inkscape",
        "wps office", "smallpdf", "ilovepdf",
        "pdf24", "adobe acrobat dc"  # DC = desktop consumer version
    ]

    official_tools = [
        "oracle", "sap", "finacle", "temenos",
        "government", "nic ", "national informatics"
    ]

    for tool in consumer_tools:
        if tool in combined:
            flags.append(
                f"⚠ Document created/edited with consumer tool: '{tool.title()}' "
                f"— official bank/government documents should not use this software"
            )
            break

    is_official = any(t in combined for t in official_tools)
    if is_official:
        flags.append("✓ Document producer matches known official/banking software")

    if not creator and not producer:
        flags.append("⚠ No software metadata found — metadata may have been deliberately stripped")

    return flags


def check_author_anomalies(meta: dict) -> list:
    """Check author field for suspicious patterns."""
    flags = []
    author = meta.get("author", "").strip()

    if not author:
        flags.append("⚠ No author field in metadata — may indicate metadata wiping")
        return flags

    flags.append(f"Document author field: '{author}'")

    # Flag if author looks like a default/generic name
    suspicious_authors = ["user", "admin", "owner", "test", "default", "unknown"]
    if author.lower() in suspicious_authors:
        flags.append(f"⚠ Author field is a generic placeholder: '{author}'")

    return flags


# ─── Main Entry Point ──────────────────────────────────────────────────────

def analyze_document_metadata(file_path: str) -> dict:
    """
    Main entry point for metadata forensics.
    Works on both PDFs and images.
    """
    ext = os.path.splitext(file_path)[1].lower()
    all_findings = []
    raw_metadata = {}

    if ext == ".pdf":
        raw_metadata = extract_pdf_metadata(file_path)
    elif ext in [".jpg", ".jpeg", ".png", ".tiff", ".bmp"]:
        raw_metadata = extract_image_metadata(file_path)
    else:
        return {
            "layer": "Metadata Forensics",
            "metadata_score": 0,
            "findings": [f"Unsupported file type for metadata analysis: {ext}"],
            "risk_flag": False
        }

    if not raw_metadata:
        all_findings.append(
            "⚠ No metadata found in document — "
            "metadata may have been stripped"
        )
        metadata_score = 40
    else:
        # Run all checks
        date_flags     = check_date_anomalies(raw_metadata)
        software_flags = check_software_anomalies(raw_metadata)
        author_flags   = check_author_anomalies(raw_metadata)
        all_findings   = date_flags + software_flags + author_flags

    # ── Run document content date validation ─────────────────────────
    # Extract text from PDF for date validation
    doc_text = ""
    if ext == ".pdf":
        try:
            import fitz
            doc      = fitz.open(file_path)
            doc_text = "".join(p.get_text() for p in doc)
            doc.close()
        except Exception:
            pass

    if doc_text:
        content_date_flags = check_document_date_anomalies(doc_text)
        all_findings      += content_date_flags

   # Score based on number and severity of warning flags
    warning_count = sum(1 for f in all_findings if "⚠" in f)

    # Impossible dates are critical — elevate score significantly
    has_impossible_dates = any(
        "impossible date" in f.lower() for f in all_findings
    )

    if has_impossible_dates:
        metadata_score = 95   # impossible dates = near certain fraud
    elif warning_count >= 3:
        metadata_score = 90
    elif warning_count == 2:
        metadata_score = 65
    elif warning_count == 1:
        metadata_score = 40
    else:
        metadata_score = 5

    return {
        "layer": "Metadata Forensics",
        "metadata_score": metadata_score,
        "raw_metadata": raw_metadata,
        "warnings_found": warning_count,
        "findings": all_findings,
        "risk_flag": metadata_score > 30
    }

def check_document_date_anomalies(text: str) -> list:
    """
    Validate dates found in document text.
    Catches impossible dates, period mismatches,
    and sequential anomalies.
    """
    flags = []

    # ── Find all DD-MM-YYYY or DD/MM/YYYY dates ───────────────────────
    date_pattern = re.compile(
        r'\b(\d{1,2})[-/\.](\d{1,2})[-/\.](\d{2,4})\b'
    )
    matches = date_pattern.findall(text)

    impossible_dates = []
    valid_dates      = []

    for day_s, month_s, year_s in matches:
        try:
            day   = int(day_s)
            month = int(month_s)
            year  = int(year_s)

            # Fix 2-digit years
            if year < 100:
                year += 2000

            # Check month range
            if month < 1 or month > 12:
                impossible_dates.append(
                    f"{day_s}-{month_s}-{year_s} "
                    f"(invalid month: {month})"
                )
                continue

            # Get max days in that month/year
            max_day = calendar.monthrange(year, month)[1]

            if day < 1 or day > max_day:
                impossible_dates.append(
                    f"{day:02d}-{month:02d}-{year} "
                    f"(invalid day: {day}, "
                    f"max for month {month}/{year} is {max_day})"
                )
            else:
                valid_dates.append((day, month, year))

        except ValueError:
            continue

    # Flag impossible dates
    if impossible_dates:
        flags.append(
            f"⚠ {len(impossible_dates)} impossible date(s) detected: "
            f"{', '.join(impossible_dates[:5])}"
        )

    # ── Check statement period consistency ────────────────────────────
    # Look for "Period: Mon YYYY - Mon YYYY" pattern
    period_pattern = re.compile(
        r'(?:period|statement|from|between)[:\s]+\w+\s+(\d{4})'
        r'\s*[-–to]+\s*\w+\s+(\d{4})',
        re.IGNORECASE
    )
    period_match = period_pattern.search(text)

    if period_match and valid_dates:
        start_year = int(period_match.group(1))
        end_year   = int(period_match.group(2))
        for day, month, year in valid_dates:
            if year < start_year or year > end_year:
                flags.append(
                    f"⚠ Transaction date {day:02d}-{month:02d}-{year} "
                    f"falls outside stated period "
                    f"({start_year}–{end_year})"
                )
                break

    # ── Check for date sequence gaps ─────────────────────────────────
    if len(valid_dates) >= 5:
        # Check if dates are monotonically increasing
        days_only = sorted(set(
            d[0] for d in valid_dates
            if d[1] == valid_dates[0][1]  # same month
        ))
        if len(days_only) > 3:
            gaps = [
                days_only[i+1] - days_only[i]
                for i in range(len(days_only)-1)
            ]
            max_gap = max(gaps)
            if max_gap > 7:
                flags.append(
                    f"⚠ Gap of {max_gap} days found in "
                    f"transaction sequence — "
                    f"missing transactions may indicate fabrication"
                )

    # ── Check for future dates ────────────────────────────────────────
    today = datetime.now()
    for day, month, year in valid_dates:
        try:
            doc_date = datetime(year, month, day)
            if doc_date > today:
                flags.append(
                    f"⚠ Future date found in document: "
                    f"{day:02d}-{month:02d}-{year} "
                    f"— document may be backdated"
                )
                break
        except ValueError:
            continue

    if not flags:
        if valid_dates:
            flags.append(
                f"✓ All {len(valid_dates)} dates validated "
                f"— no calendar anomalies detected"
            )

    return flags