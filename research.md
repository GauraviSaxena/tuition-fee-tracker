# Research — Tuition Fee Follow-Up & Pending Dues Tracker

## The Problem (5 lines)
Small local tuition centres track monthly fees in paper spiral registers across multiple batches.
Because payments happen in mixed modes (cash, UPI, Paytm) and often in partial amounts, the teacher spends 30–40 minutes every week flipping pages to find who is still pending.
Students frequently promise to pay "after leave", "on Monday", or "salary aane par", which gets forgotten when buried in handwritten notes.
Due to this, overdue fees silently pile up for 2–3 weeks before a polite reminder is sent to parents.
A simple local tracker reading the register CSV instantly highlights pending/partial dues, overdue days, and generates ready-to-send WhatsApp reminders.

## 2 Existing Solutions & Why They Don't Fit
1. **Classplus / Teachmint (Full Coaching Management Apps)**
   - Built for large coaching institutes with student logins, online classes, tests, and payment gateways.
   - Too heavy and pushy for a neighbourhood tutor who only wants to glance at pending fees and copy a WhatsApp message without asking parents to download an app.
2. **Khatabook / OkCredit (General Ledger Apps)**
   - Designed for retail kirana shops tracking daily credit/debit bills, not recurring monthly tuition batches.
   - They don't model batch timings, monthly `due_day` (5th vs 10th), grace periods, or partial-fee follow-up notes like "absent for 5 days" or "remaining ₹300 on Monday".

## 2 Sources I Read
1. **Khatabook / Small Business Digital Ledger Adoption in India (General Product Flow)**
   - Explored how neighbourhood businesses adopt digital tools only when they mirror familiar paper formats.
   - Learned that forcing full KYC/online payment links causes friction; manual entry with WhatsApp reminder sharing gets much higher daily usage.
   - Applied this directly by keeping the CSV identical to the teacher's handwritten register columns.
2. **Python `csv` & Flask Documentation (`docs.python.org` / `flask.palletsprojects.com`)**
   - Checked standard `csv.DictReader` parsing and UTF-8 handling for mixed Hindi/English notes.
   - Learned how to cleanly parse `YYYY-MM-DD` dates using `datetime.date` for exact overdue-day calculation.
   - Used these docs to keep the entire app lightweight with zero external database setup.