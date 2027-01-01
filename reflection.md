# Reflection

## What I got wrong at the start
When I started this project, I underestimated how messy real-world paper register data can be. Translating handwritten notes like partial payments, mixed modes (cash, UPI, Paytm), and casual promises into a clean `data.csv` with consistent `YYYY-MM-DD` dates took much longer than I expected. I also got confused about how overdue days and grace periods should work for partial payments versus completely unpaid entries. On top of that, I made small organizational mistakes along the way—like accidentally saving `fieldwork.md` inside a subfolder of the same name and almost forgetting to blur the phone numbers on the tuition board photo before finalizing my evidence.

## What I would cut if I had less time
If I had to build a minimal version under a tighter deadline, I would cut the extra UI polish, color-coded modal previews, and the CSV upload/backup flow. A teacher like Anju Ma'am—who even runs classes three times a day during exams and full schedules on Sundays—mostly needs speed and clarity. A single clean table loaded directly from `data.csv` with overdue counts and a one-click "Copy WhatsApp Reminder" button would have solved 90% of the real problem with much less code.

## Where AI helped
Using AI (Antigravity) saved a lot of time on the boilerplate setup. It quickly structured the Flask backend (`app.py`), wired up the `csv` parsing and validation logic, and built a clean, offline-ready HTML/CSS dashboard without any external dependencies. That allowed me to focus more on understanding the teacher's actual workflow and verifying that the 25 anonymized entries (`S01`–`S25`) matched the dashboard calculations properly.

## Where AI wasted time
AI wasn't helpful everywhere and actually slowed me down when I gave broad prompts. Initially, it generated generic 10-row sample data instead of matching my real 25-row fieldwork schema, so I had to re-prompt and verify every column and edge case manually. It also couldn't handle local privacy steps like blurring the board photos or fixing my Windows folder nesting and file extensions (`All files` vs `.txt`), which I had to sort out by hand.