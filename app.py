"""
Tuition Fee Follow-Up & Pending Dues Tracker
Built for a local tuition teacher in Shahdara, Delhi.
Uses only Python standard library + Flask (no database, no external APIs).
"""

import calendar
import csv
import io
import math
import os
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode

from flask import (
    Flask,
    Response,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)

# ---------------------------------------------------------------------------
# App configuration & file paths
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "data.csv"

REQUIRED_COLUMNS = ("student_id", "monthly_fee", "due_day", "amount_paid", "status")
ALLOWED_STATUSES = ("paid", "partial", "pending")
DEFAULT_GRACE_DAYS = 3
MAX_GRACE_DAYS = 60

# Files bundled inside the downloadable project .zip
BUNDLE_FILES = (
    "app.py",
    "templates/index.html",
    "static/style.css",
    "requirements.txt",
    "README.md",
)

app = Flask(__name__)
# Limit CSV uploads to 5 MB so large accidental files are rejected safely
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------
def format_inr(amount: float) -> str:
    """Format a number in Indian Rupee notation (e.g., 125000 -> ₹1,25,000)."""
    sign = "-" if amount < 0 else ""
    value = abs(round(amount, 2))

    whole = int(value)
    paise = round((value - whole) * 100)
    if paise == 100:
        whole += 1
        paise = 0

    whole_str = str(whole)
    if len(whole_str) > 3:
        last_three = whole_str[-3:]
        rest = whole_str[:-3]
        groups = []
        while len(rest) > 2:
            groups.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.insert(0, rest)
        formatted_whole = ",".join(groups) + "," + last_three
    else:
        formatted_whole = whole_str

    if paise > 0:
        return f"{sign}₹{formatted_whole}.{paise:02d}"
    return f"{sign}₹{formatted_whole}"


def ordinal(day: int) -> str:
    """Convert day number into English ordinal (1 -> 1st, 2 -> 2nd, 5 -> 5th)."""
    if 11 <= (day % 100) <= 13:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th")
    return f"{day}{suffix}"


def build_whatsapp_message(student: dict) -> str:
    """Create a polite Hinglish fee reminder ready to copy into WhatsApp."""
    sid = student["student_id"]
    pending_str = format_inr(student["pending_amount"])
    due_str = ordinal(student["due_day"])

    if student["pending_amount"] <= 0:
        return (
            f"Namaste! {sid} ki is mahine ki tuition fees record clear dikha raha hai. "
            f"Kripya confirm kar dein. Thank you!"
        )

    if student["status"] == "partial" and student["amount_paid"] > 0:
        paid_str = format_inr(student["amount_paid"])
        return (
            f"Namaste! {sid} ki is mahine ki {pending_str} tuition fees "
            f"(due {due_str}) pending hai ({paid_str} mil chuke hain). "
            f"Kripya jaldi clear kar dein. Thank you!"
        )

    return (
        f"Namaste! {sid} ki is mahine ki {pending_str} tuition fees "
        f"(due {due_str}) pending hai. Kripya jaldi clear kar dein. Thank you!"
    )


# ---------------------------------------------------------------------------
# Query parameter & CSV parsing helpers
# ---------------------------------------------------------------------------
def parse_grace_days(raw_value) -> int:
    """Safely parse grace period days from query string (clamped 0..60)."""
    if raw_value is None or str(raw_value).strip() == "":
        return DEFAULT_GRACE_DAYS
    try:
        days = int(str(raw_value).strip())
    except ValueError:
        return DEFAULT_GRACE_DAYS
    return max(0, min(MAX_GRACE_DAYS, days))


def parse_ref_date(raw_value) -> date:
    """Safely parse YYYY-MM-DD reference date; default to today."""
    if raw_value:
        try:
            return datetime.strptime(str(raw_value).strip(), "%Y-%m-%d").date()
        except ValueError:
            pass
    return date.today()


def parse_amount(raw_value: str) -> float:
    """Parse rupee amount strings, stripping optional ₹, Rs., spaces, and commas."""
    cleaned = (
        raw_value.replace("₹", "")
        .replace("Rs.", "")
        .replace("Rs", "")
        .replace(",", "")
        .strip()
    )
    value = float(cleaned)
    if not math.isfinite(value):
        raise ValueError("Amount must be a finite number")
    return round(value, 2)


def is_valid_paid_date(raw_date: str) -> bool:
    """Check if a non-empty paid_date matches a common date format."""
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            datetime.strptime(raw_date, fmt)
            return True
        except ValueError:
            continue
    return False


def compute_due_date(ref_date: date, due_day: int) -> date:
    """
    Build the due date in the reference month.
    Clamps due_day to the last day of the month (e.g., 31 -> 28 in Feb).
    """
    last_day = calendar.monthrange(ref_date.year, ref_date.month)[1]
    return date(ref_date.year, ref_date.month, min(due_day, last_day))


def parse_csv_text(csv_text: str, ref_date: date, grace_days: int) -> dict:
    """
    Safely parse and validate CSV content row by row.
    Never raises on bad/missing/corrupt rows — instead collects human-readable
    warnings explaining which row numbers were skipped and why.
    """
    warnings = []
    valid_rows = []

    if not csv_text or not csv_text.strip():
        return {
            "header_error": "CSV file is empty. Please upload a file with student fee rows.",
            "valid_rows": [],
            "warnings": [],
        }

    reader = csv.DictReader(io.StringIO(csv_text))
    if not reader.fieldnames:
        return {
            "header_error": "Could not read header row from the CSV file.",
            "valid_rows": [],
            "warnings": [],
        }

    # Normalize column headers so extra spaces or capitalization do not break parsing
    normalized_headers = [
        (h or "").strip().lower() for h in reader.fieldnames if h is not None
    ]
    reader.fieldnames = [
        (h or "").strip().lower() if h is not None else ""
        for h in reader.fieldnames
    ]

    missing_cols = [col for col in REQUIRED_COLUMNS if col not in normalized_headers]
    if missing_cols:
        return {
            "header_error": (
                "Missing required column(s): "
                + ", ".join(missing_cols)
                + ". Expected columns: student_id,batch_time,monthly_fee,due_day,paid_date,amount_paid,status,notes"
            ),
            "valid_rows": [],
            "warnings": [],
        }

    # Row 1 is the header, so student rows start at row 2
    for row_num, raw_row in enumerate(reader, start=2):
        # Skip completely blank lines silently
        named_values = [
            (raw_row.get(col) or "").strip()
            for col in reader.fieldnames
            if col
        ]
        if not any(named_values):
            continue

        student_id = (raw_row.get("student_id") or "").strip()
        batch_time = (raw_row.get("batch_time") or "").strip() or "Not set"
        monthly_fee_raw = (raw_row.get("monthly_fee") or "").strip()
        due_day_raw = (raw_row.get("due_day") or "").strip()
        paid_date = (raw_row.get("paid_date") or "").strip()
        amount_paid_raw = (raw_row.get("amount_paid") or "").strip()
        status = (raw_row.get("status") or "").strip().lower()
        notes = (raw_row.get("notes") or "").strip()

        row_errors = []

        # Validate student_id
        if not student_id:
            row_errors.append("missing student_id")

        # Validate monthly_fee (> 0)
        monthly_fee = None
        if not monthly_fee_raw:
            row_errors.append("missing monthly_fee")
        else:
            try:
                monthly_fee = parse_amount(monthly_fee_raw)
                if monthly_fee <= 0:
                    row_errors.append(f"invalid monthly_fee '{monthly_fee_raw}' (must be > 0)")
            except ValueError:
                row_errors.append(f"invalid monthly_fee '{monthly_fee_raw}'")

        # Validate due_day (1..31)
        due_day = None
        if not due_day_raw:
            row_errors.append("missing due_day")
        else:
            try:
                due_day_float = float(due_day_raw)
                if not due_day_float.is_integer():
                    raise ValueError("not an integer")
                due_day = int(due_day_float)
                if due_day < 1 or due_day > 31:
                    row_errors.append(f"invalid due_day '{due_day_raw}' (must be 1 to 31)")
            except ValueError:
                row_errors.append(f"invalid due_day '{due_day_raw}' (must be 1 to 31)")

        # Validate amount_paid (defaults to 0 when blank, must be >= 0)
        amount_paid = 0.0
        if amount_paid_raw:
            try:
                amount_paid = parse_amount(amount_paid_raw)
                if amount_paid < 0:
                    row_errors.append(f"invalid amount_paid '{amount_paid_raw}' (cannot be negative)")
            except ValueError:
                row_errors.append(f"invalid amount_paid '{amount_paid_raw}'")

        # Validate status
        if not status:
            row_errors.append("missing status (expected paid, partial, or pending)")
        elif status not in ALLOWED_STATUSES:
            row_errors.append(
                f"invalid status '{status}' (expected paid, partial, or pending)"
            )

        # If any required field failed, skip row and record a clear warning
        if row_errors:
            label = f" ({student_id})" if student_id else ""
            warnings.append(
                {
                    "row": row_num,
                    "reason": f"Row {row_num}{label}: skipped — " + "; ".join(row_errors) + ".",
                }
            )
            continue

        # Soft checks that do NOT drop the student row
        flags = []
        if paid_date and not is_valid_paid_date(paid_date):
            flags.append(f"Unrecognized paid_date '{paid_date}'")
        if amount_paid > monthly_fee:
            flags.append(f"Overpaid by {format_inr(amount_paid - monthly_fee)}")
        if status == "paid" and amount_paid < monthly_fee:
            flags.append("Marked paid but amount < fee")
        if status == "pending" and amount_paid > 0:
            flags.append("Marked pending but has payment")

        # Calculate due date, pending balance, and overdue state
        pending_amount = round(max(0.0, monthly_fee - amount_paid), 2)
        due_date_obj = compute_due_date(ref_date, due_day)
        cutoff_date = due_date_obj + timedelta(days=grace_days)

        raw_days_past_due = (ref_date - due_date_obj).days
        days_past_due = max(0, raw_days_past_due)
        days_past_grace = max(0, (ref_date - cutoff_date).days)

        is_actionable = status in ("pending", "partial")
        is_overdue = is_actionable and pending_amount > 0 and ref_date > cutoff_date

        if status == "paid" and pending_amount == 0:
            overdue_state = "paid"
            overdue_label = "Paid"
        elif is_overdue:
            overdue_state = "overdue"
            overdue_label = f"Overdue ({days_past_due}d past due)"
        elif is_actionable and pending_amount > 0 and raw_days_past_due >= 0:
            overdue_state = "grace"
            grace_left = (cutoff_date - ref_date).days
            if grace_left == 0:
                overdue_label = "Grace ends today"
            else:
                overdue_label = f"Grace period ({grace_left}d left)"
        elif is_actionable and pending_amount == 0:
            overdue_state = "check"
            overdue_label = "₹0 pending (check status)"
        else:
            days_until_due = (due_date_obj - ref_date).days
            overdue_state = "upcoming"
            if days_until_due == 1:
                overdue_label = "Due tomorrow"
            else:
                overdue_label = f"Due in {days_until_due}d"

        student = {
            "row_num": row_num,
            "student_id": student_id,
            "batch_time": batch_time,
            "monthly_fee": monthly_fee,
            "monthly_fee_fmt": format_inr(monthly_fee),
            "due_day": due_day,
            "due_day_ordinal": ordinal(due_day),
            "due_date": due_date_obj.strftime("%Y-%m-%d"),
            "paid_date": paid_date,
            "amount_paid": amount_paid,
            "amount_paid_fmt": format_inr(amount_paid),
            "pending_amount": pending_amount,
            "pending_amount_fmt": format_inr(pending_amount),
            "status": status,
            "notes": notes,
            "flags": flags,
            "raw_days_past_due": raw_days_past_due,
            "days_past_due": days_past_due,
            "days_past_grace": days_past_grace,
            "is_overdue": is_overdue,
            "overdue_state": overdue_state,
            "overdue_label": overdue_label,
        }
        student["whatsapp_message"] = build_whatsapp_message(student) if is_actionable else ""
        valid_rows.append(student)

    return {
        "header_error": None,
        "valid_rows": valid_rows,
        "warnings": warnings,
    }


def load_dashboard_data(ref_date: date, grace_days: int, sort_by: str = "pending") -> dict:
    """Read data.csv from disk and compute summary cards + sorted tables."""
    if not DATA_FILE.exists():
        return {
            "file_exists": False,
            "last_updated": "Not found",
            "ref_date": ref_date.strftime("%Y-%m-%d"),
            "grace_days": grace_days,
            "sort_by": sort_by,
            "header_error": "data.csv was not found in the project folder. Please upload a CSV file.",
            "warnings": [],
            "summary": {
                "total_students": 0,
                "expected_fees": 0.0,
                "expected_fees_fmt": format_inr(0),
                "collected_fees": 0.0,
                "collected_fees_fmt": format_inr(0),
                "pending_dues": 0.0,
                "pending_dues_fmt": format_inr(0),
                "overdue_count": 0,
                "pending_count": 0,
                "paid_count": 0,
            },
            "pending_rows": [],
            "all_rows": [],
        }

    raw_bytes = DATA_FILE.read_bytes()
    try:
        csv_text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        csv_text = raw_bytes.decode("latin-1", errors="replace")

    mtime = datetime.fromtimestamp(DATA_FILE.stat().st_mtime)
    parsed = parse_csv_text(csv_text, ref_date, grace_days)
    valid_rows = parsed["valid_rows"]

    expected_fees = round(sum(r["monthly_fee"] for r in valid_rows), 2)
    collected_fees = round(sum(r["amount_paid"] for r in valid_rows), 2)
    pending_dues = round(sum(r["pending_amount"] for r in valid_rows), 2)
    overdue_count = sum(1 for r in valid_rows if r["is_overdue"])
    paid_count = sum(1 for r in valid_rows if r["status"] == "paid")

    # Actionable follow-up list: every student with status pending or partial
    pending_rows = [r for r in valid_rows if r["status"] in ("pending", "partial")]

    if sort_by == "overdue":
        pending_rows.sort(
            key=lambda r: (
                not r["is_overdue"],
                -r["days_past_due"],
                -r["pending_amount"],
                r["student_id"],
            )
        )
    else:
        # Default: highest pending amount first, tie-break by most days past due
        pending_rows.sort(
            key=lambda r: (
                -r["pending_amount"],
                -r["days_past_due"],
                r["student_id"],
            )
        )

    # Full list keeps natural student order for easy verification
    all_rows = sorted(valid_rows, key=lambda r: r["row_num"])

    return {
        "file_exists": True,
        "last_updated": mtime.strftime("%d %b %Y, %I:%M %p"),
        "ref_date": ref_date.strftime("%Y-%m-%d"),
        "grace_days": grace_days,
        "sort_by": sort_by,
        "header_error": parsed["header_error"],
        "warnings": parsed["warnings"],
        "summary": {
            "total_students": len(valid_rows),
            "expected_fees": expected_fees,
            "expected_fees_fmt": format_inr(expected_fees),
            "collected_fees": collected_fees,
            "collected_fees_fmt": format_inr(collected_fees),
            "pending_dues": pending_dues,
            "pending_dues_fmt": format_inr(pending_dues),
            "overdue_count": overdue_count,
            "pending_count": len(pending_rows),
            "paid_count": paid_count,
        },
        "pending_rows": pending_rows,
        "all_rows": all_rows,
    }


def generate_pending_report_csv(dashboard: dict) -> str:
    """Generate pending_report.csv text from the current dashboard state."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "student_id",
            "batch_time",
            "monthly_fee_inr",
            "amount_paid_inr",
            "pending_amount_inr",
            "due_day",
            "due_date",
            "days_past_due",
            "grace_period_days",
            "reference_date",
            "overdue_status",
            "status",
            "notes",
            "whatsapp_reminder",
        ]
    )

    for row in dashboard["pending_rows"]:
        writer.writerow(
            [
                row["student_id"],
                row["batch_time"],
                row["monthly_fee"],
                row["amount_paid"],
                row["pending_amount"],
                row["due_day"],
                row["due_date"],
                row["days_past_due"],
                dashboard["grace_days"],
                dashboard["ref_date"],
                row["overdue_label"],
                row["status"],
                row["notes"],
                row["whatsapp_message"],
            ]
        )

    return output.getvalue()


# ---------------------------------------------------------------------------
# Flask routes
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    """Render the main dashboard page."""
    grace_days = parse_grace_days(request.args.get("grace_days"))
    ref_date = parse_ref_date(request.args.get("ref_date"))
    sort_by = request.args.get("sort", "pending")
    if sort_by not in ("pending", "overdue"):
        sort_by = "pending"

    dashboard = load_dashboard_data(ref_date, grace_days, sort_by)

    upload_notice = None
    if request.args.get("uploaded") == "1":
        skipped = len(dashboard["warnings"])
        if skipped:
            upload_notice = {
                "type": "warning",
                "text": (
                    f"Uploaded new data.csv ({dashboard['summary']['total_students']} valid rows loaded; "
                    f"{skipped} row(s) skipped — see warning box below)."
                ),
            }
        else:
            upload_notice = {
                "type": "success",
                "text": (
                    f"Uploaded new data.csv successfully! "
                    f"{dashboard['summary']['total_students']} valid rows loaded with no errors."
                ),
            }
    elif request.args.get("error"):
        upload_notice = {
            "type": "error",
            "text": request.args.get("error"),
        }

    return render_template(
        "index.html",
        dashboard=dashboard,
        upload_notice=upload_notice,
    )


@app.route("/api/dashboard")
def api_dashboard():
    """JSON endpoint used when the user edits Grace Period, Reference Date, or Sort."""
    grace_days = parse_grace_days(request.args.get("grace_days"))
    ref_date = parse_ref_date(request.args.get("ref_date"))
    sort_by = request.args.get("sort", "pending")
    if sort_by not in ("pending", "overdue"):
        sort_by = "pending"

    dashboard = load_dashboard_data(ref_date, grace_days, sort_by)
    return jsonify(dashboard)


@app.route("/upload", methods=["POST"])
def upload_csv():
    """Validate and save an uploaded data.csv file without crashing on bad data."""
    grace_days = parse_grace_days(request.form.get("grace_days"))
    ref_date = parse_ref_date(request.form.get("ref_date"))

    def redirect_with_params(**extra):
        params = {
            "grace_days": grace_days,
            "ref_date": ref_date.strftime("%Y-%m-%d"),
        }
        params.update(extra)
        return redirect(url_for("index") + "?" + urlencode(params))

    uploaded_file = request.files.get("file")
    if not uploaded_file or not uploaded_file.filename:
        return redirect_with_params(error="No file selected. Please choose a .csv file.")

    if not uploaded_file.filename.lower().endswith(".csv"):
        return redirect_with_params(
            error="Invalid file type. Please upload a .csv file (not Excel .xlsx or PDF)."
        )

    raw_bytes = uploaded_file.read()
    try:
        csv_text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        csv_text = raw_bytes.decode("latin-1", errors="replace")

    # Check headers before replacing the existing working data.csv
    check = parse_csv_text(csv_text, ref_date, grace_days)
    if check["header_error"]:
        return redirect_with_params(
            error=f"Upload rejected (existing data kept safe): {check['header_error']}"
        )

    # Atomic replace so a partial write can never corrupt data.csv
    tmp_file = BASE_DIR / ".data.csv.tmp"
    tmp_file.write_text(csv_text, encoding="utf-8")
    os.replace(tmp_file, DATA_FILE)

    return redirect_with_params(uploaded="1")


@app.route("/download/pending-report")
def download_pending_report():
    """Download pending_report.csv matching the current live threshold settings."""
    grace_days = parse_grace_days(request.args.get("grace_days"))
    ref_date = parse_ref_date(request.args.get("ref_date"))
    sort_by = request.args.get("sort", "pending")
    if sort_by not in ("pending", "overdue"):
        sort_by = "pending"

    dashboard = load_dashboard_data(ref_date, grace_days, sort_by)
    csv_content = generate_pending_report_csv(dashboard)

    # Prepend UTF-8 BOM so Microsoft Excel renders the ₹ symbol properly
    payload = ("\ufeff" + csv_content).encode("utf-8")
    return Response(
        payload,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="pending_report.csv"'},
    )


@app.route("/download/bundle")
def download_bundle():
    """Download a complete .zip bundle with app code, current data.csv, and pending_report.csv."""
    grace_days = parse_grace_days(request.args.get("grace_days"))
    ref_date = parse_ref_date(request.args.get("ref_date"))
    sort_by = request.args.get("sort", "pending")
    if sort_by not in ("pending", "overdue"):
        sort_by = "pending"

    dashboard = load_dashboard_data(ref_date, grace_days, sort_by)
    report_csv = "\ufeff" + generate_pending_report_csv(dashboard)

    zip_buffer = io.BytesIO()
    folder_prefix = "tuition-fee-tracker"

    with zipfile.ZipFile(zip_buffer, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel_path in BUNDLE_FILES:
            full_path = BASE_DIR / rel_path
            if full_path.exists():
                zf.write(full_path, arcname=f"{folder_prefix}/{rel_path}")

        if DATA_FILE.exists():
            zf.write(DATA_FILE, arcname=f"{folder_prefix}/data.csv")

        zf.writestr(
            f"{folder_prefix}/pending_report.csv",
            report_csv.encode("utf-8"),
        )

    zip_buffer.seek(0)
    return send_file(
        zip_buffer,
        mimetype="application/zip",
        as_attachment=True,
        download_name="tuition-fee-tracker.zip",
    )


@app.errorhandler(413)
def file_too_large(_error):
    """Handle files larger than MAX_CONTENT_LENGTH gracefully."""
    return (
        redirect(
            url_for("index")
            + "?"
            + urlencode({"error": "File is too large. Please upload a CSV smaller than 5 MB."})
        ),
        302,
    )


if __name__ == "__main__":
    print("Starting Tuition Fee Follow-Up & Pending Dues Tracker...")
    print("Open http://127.0.0.1:5000 in your browser")
    app.run(debug=True, host="127.0.0.1", port=5000)
