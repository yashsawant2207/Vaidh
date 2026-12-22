# Vaidh — User's Guide

> **A plain-English legal case workbench — built to be actually usable by lawyers.**  
> Open client files, search court judgments and statutes, check conflicting payment claims, and review meeting tasks. Every answer links straight back to its exact source wording. Runs 100% locally — no logins, cloud uploads, or paid APIs.

---

## Quick Start

```powershell
.venv\Scripts\uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000** in your browser.
- Use the **Matter button** (top-right) to switch between **Matter A (Contractor Payment)** and **Matter B (Supplier Dispute)**, or change Client A's active reply copy (**Original v1** vs **Corrected v2**).
- Switch interface labels between **EN | HI | MR** in the top bar.
- Press the dark navy **Reset** button (top-right corner) anytime to start fresh.

---

## 1. `Files` — Open, Read & Check Case Files

![Vaidh Files Tab](screenshots/01_document_ingestion.png)

- **Upload a PDF or scan:** Click **Upload PDF** (choose English or Hindi/English). Scanned pages are read automatically, and duplicate files are flagged right away.
- **Open any client or law file:** Click a file card to load its wording into the **Original Source** panel on the right.
- **Switch text vs physical page image:** Inside **Original Source**, click **Text** or **Page** to check the actual scanned/PDF page visually:

![Original PDF Page View](screenshots/01b_inspector_pdf_view.png)

- **Jump to key details:** Click pastel tags (`Amount`, `Date`, `Party`, `Law`, `Invoice`) to highlight where each appears.
- **Switch reply copies:** Use **Original (v1)** / **Corrected (v2)** to choose which reply copy is currently in use.

---

## 2. `Find Law` — Ask a Legal Question

![Vaidh Find Law Tab](screenshots/02_library_search.png)

- **Type a question** or click a quick sample chip (`Penalty limit (Sec. 74)`, `No-dues certificate`, `Contract Act wording`).
- **One-click petition research:** Click **Find law for Client A’s petition** to automatically look up law relevant to Client A's petition without typing.
- **Optional plain-English Search options:** Switch search style (`Best match + re-ranked`, `Combined`, `By meaning only`, `Exact words only`), filter by source type/court/date, or toggle **Follow links between judgments and cited law sections**.
- **Verify every sentence:** Click **Read source** beside any sentence in the **Short Answer**, or click any matching passage card below it. Points that limit or weaken your client's position are tagged **Note / limit**.

---

## 3. `Check Claims` — Who Says What About the Payment?

![Vaidh Check Claims Tab](screenshots/03_case_review.png)

- **Side-by-side comparison:** See **Our Client (Petition)** vs **Other Side (Reply)** in plain English (`Partially paid` vs `Paid in full`, `INR 80,000` vs `INR 480,000`, `Not stated` vs `28 March 2026`). Click any value to read the exact sentence it came from.
- **Swap only the cited reply (`v1` vs `v2`):** Use **Try Changing Only the Cited Copy** to keep the exact same 28 March statement and watch its verdict flip from **Backed by cited text** (v1) to **Not backed** (v2).
- **Check archived links:** After switching to **Corrected reply (v2)**, click **Open old v1 quote** to confirm the older link still opens the original copy with a clear amber **Older copy (v1)** notice:

![Case Review v2 with Older Copy Notice](screenshots/03b_case_review_v2_superseded.png)

---

## 4. `Meeting Notes` — What Came Out of Client A's Meeting?

![Vaidh Meeting Notes Tab](screenshots/04_meeting_minutes.png)

- Clean organized checklist: **Tasks to Do** (*Who* / *Due*, marking missing values clearly as **Not assigned** / **No deadline**), **What Was Decided**, **Files & Gaps Mentioned**, **Suggestions (Not Yet Agreed)**, **Key Dates & Deadlines**, **Key Facts & Law Cited**, **Risks to Watch**, and **Questions Still Open**.
- Click any item — or click **Read full labelled transcript** — to highlight the exact spoken words on the right.

---

## 5. `Benchmarks` — For Reviewers & Technical Checks

![Vaidh Benchmarks Tab](screenshots/05_system_stats.png)

All technical scores, evaluation logs, speed/RAM benchmarks, safety scenario checks (`5/5 PASS`), and **Test Error Handling** buttons (`Simulate Ranking Model Failure` and `Test Unreadable PDF`) live neatly here so the 4 lawyer tabs stay calm and clutter-free.

---

## 6. Client Privacy (`Matter B`)

![Matter B Isolation Proof](screenshots/06_client_b_isolation.png)

Switching to **Matter B · Supplier Dispute** hides Client A's files, payment comparison, meeting notes, and cached outputs completely (blocked with `HTTP 403`). Only shared public law and Client B's own documents are accessible.
