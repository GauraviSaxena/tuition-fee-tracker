# Tuition Fee Follow-Up & Pending Dues Tracker

A lightweight, single-purpose web app built for a local tuition teacher in **Shahdara, Delhi** to track monthly fees, spot overdue dues, copy polite Hinglish WhatsApp reminders, and export updated reports.

Built with **Python + Flask** and plain **HTML / CSS / Vanilla JS** — no database, no login, no external APIs, and no heavy frontend frameworks.

---
## Demo Video
[Watch 3-minute screen recording](https://drive.google.com/file/d/1tvBuh9lQq6o8SiuQr2puuRnp7j6WCJxe/view?usp=sharing)

---
## Project Structure

```text
tuition-fee-tracker/
├── app.py                  # Flask server, CSV validation, overdue logic, report & zip exports
├── templates/
│   └── index.html          # Responsive dashboard UI + minimal Vanilla JS
├── static/
│   └── style.css           # Clean, warm light-mode styling (offline-friendly)
├── data.csv                # 25-row anonymized dataset (replace or upload your own anytime)
├── requirements.txt        # Python dependency (Flask)
└── README.md               # Setup guide, output placeholder, and known limitations
```

---

## How to Run Locally

```bash
pip install -r requirements.txt
python app.py
```

Then open **http://127.0.0.1:5000** in your browser.

---

## CSV Format

Upload any `.csv` file using these columns:

```csv
student_id,batch_time,monthly_fee,due_day,paid_date,amount_paid,status,notes
```

| Column | Required | Accepted Values |
| :--- | :---: | :--- |
| `student_id` | Yes | Non-empty ID (e.g., `S01`, `S02`) |
| `batch_time` | No | Free text (defaults to `Not set`) |
| `monthly_fee` | Yes | Positive number (`1200`, `₹1,200`, `1200.50`) |
| `due_day` | Yes | Whole number from `1` to `31` (clamped to month end, e.g., `31` → `28` in Feb) |
| `paid_date` | No | `YYYY-MM-DD`, `DD-MM-YYYY`, or `DD/MM/YYYY` |
| `amount_paid` | No | Number `>= 0` (defaults to `0` if blank) |
| `status` | Yes | `paid`, `partial`, or `pending` (case-insensitive) |
| `notes` | No | Free text |

### Safe Row Validation
- Corrupt, incomplete, or invalid rows **never crash the app**.
- Skipped rows appear in a **yellow warning box** with their exact CSV row number and reason (e.g., `missing student_id`, `invalid monthly_fee`, `invalid status`).
- Completely invalid uploads (wrong file type or missing required column headers) are rejected **without overwriting** your existing `data.csv`.

---

## Core Features

1. **Upload `data.csv` anytime** — persists locally to `data.csv` using an atomic write.
2. **Live-editable thresholds** — adjust **Grace Period (days)** (default: `3`) and **Reference Date** (default: today) to recalculate overdue counts immediately via `/api/dashboard`.
3. **5 Summary Cards** — Total Students, Total Expected Fees (`₹`), Total Collected (`₹`), Total Pending Dues (`₹`), and Overdue Count using Indian number formatting (e.g., `₹1,25,000`).
4. **Actionable Follow-Up Table** — lists every `pending` and `partial` student sorted by highest pending amount / most days overdue, with a filter for **Overdue Only** and one-click **Copy WhatsApp Reminder** in polite Hinglish.
5. **Exports**:
   - **Pending Summary CSV (`pending_report.csv`)** — UTF-8 BOM encoded so Excel displays `₹` cleanly.
   - **Complete Bundle (`tuition-fee-tracker.zip`)** — packages the app code, current `data.csv`, and freshly generated `pending_report.csv`.

---

## Real Output (Placeholder)

> _Replace this section after uploading your real 20+ row `data.csv`._

With the included 8-row sample `data.csv` (Reference Date: `2026-12-30`, Grace Period: `3` days):

- **Total Students:** `8` (`3` fully paid)
- **Total Expected Fees:** `₹10,000`
- **Total Collected:** `₹5,000` (`50%`)
- **Total Pending Dues:** `₹5,000` (`5` students open)
- **Overdue Count:** `4` (`S03`, `S05`, `S06`, `S02`; `S07` is within the 3-day grace period and flips to overdue when grace is lowered to `1` day)

Sample WhatsApp reminder copied for `S02`:

> `Namaste! S02 ki is mahine ki ₹400 tuition fees (due 5th) pending hai (₹600 mil chuke hain). Kripya jaldi clear kar dein. Thank you!`

_[Add screenshot or paste summary metrics from your real dataset here]_

---

## What It Gets Wrong (Known Limitations)

Being honest about shortcuts in a single-file local tool:

1. **Single-month snapshot only:** Due dates are always evaluated in the **Reference Date's month**. It does not track multi-month arrears (e.g., November + December unpaid together) or advance payments across months.
2. **No student/parent names or phone numbers:** Reminders use `student_id` (e.g., `S02`) and rely on manual paste into WhatsApp rather than deep-linking `wa.me/<phone>`.
3. **No persistence for grace period / reference date on disk:** Those live in the URL query string and default back to `3` days / today on a fresh visit to `/`.
4. **No duplicate `student_id` detection:** If the same student appears twice in `data.csv`, both rows are counted separately in totals.
5. **Unescaped commas in `notes`:** If a teacher manually types an unquoted comma inside `notes` (e.g., `Paid cash, balance Friday`), CSV column parsing can shift later values (though validation still prevents crashes).
6. **Status vs. payment mismatches are flagged, not auto-corrected:** If a row says `paid` with `amount_paid < monthly_fee`, it stays in the record with a warning flag rather than silently overwriting what the teacher entered.
7. **Local single-user tool only:** Uploaded `data.csv` overwrites the single local file on disk — there is no undo history, authentication, or multi-user concurrency protection.
