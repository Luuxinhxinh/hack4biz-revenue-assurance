# RevAssure AI — Hack4Biz 2026 Season 1 (Round 2, Topic 2)

**Topic:** AI Merchant Revenue Assurance Agent (VPBank)  
**Primary Segment Focus:** Vietnamese Household Businesses (*Hộ kinh doanh*) operating omnichannel without dedicated accounting staff, supporting full-portfolio coverage across all **40 merchants / 2,400 orders** (`2026-09-01` to `2026-12-02`).  
**Planned MVP Stack:** Next.js (TypeScript) + Python FastAPI (Deterministic Rules Engine + SQLite) + Gemini API (with offline deterministic fallback).

---

## Project Directory Structure

```text
hack4biz-revenue-assurance/
├── README.md                                  # Master project index & deliverable tracker
├── .gitignore                                 # Python, Next.js, env & OS ignore rules
├── source_materials/                          # Official competition brief & raw uploads
│   ├── H4B_S1_Round_2_Topic_2_Case_Study.pdf
│   ├── H4B_S1_Round_2_Topic_2_dataset.zip
│   └── competition_announcement.md
├── dataset/                                   # Extracted sandbox dataset (28 files)
│   ├── README.md & FOR_TEAMS.md
│   ├── data/                                  # 14 CSVs + revenue_assurance.sqlite + _manifest.json
│   ├── reference/                             # contracts, sla_policies, chart_of_accounts, root_causes
│   ├── practice_set/                          # 50-order verification set (practice_t2_payouts.csv)
│   ├── docs/                                  # data-dictionary, reconciliation-rules, vpbank snapshot
│   └── samples/                               # worked_examples.md
├── deliverables/                              # Submission deliverables (1–11)
│   ├── 01_Project_Overview/                   # Pending (.pptx <= 10 slides + Section 8.2 ROI)
│   ├── 02_BRD/                                # DONE: H4B_Topic2_BRD_RevAssure_AI.docx
│   ├── 03_Business_Flow_Diagram/              # DONE: As-Is & To-Be PNG + Mermaid + MD
│   ├── 04_Use_Cases_and_User_Stories/         # DONE: UC-01..10 & US-01..18 (DOCX + MD)
│   ├── 05_Wireframe_UI_Mockup/                # Pending
│   ├── 06_Sequence_Diagram/                   # Pending
│   ├── 07_API_Specification/                  # Pending
│   ├── 08_Prompt_Engineering_Document/        # Pending (must match mvp/ code)
│   └── 11_Video_Demo/                         # Pending (3-5 min demo script & recording)
├── mvp/                                       # Deliverable 9 & 10: Runnable MVP + Testing README
│   ├── backend/                               # Python FastAPI + Deterministic Engine + Gemini
│   └── frontend/                              # Next.js (TypeScript) UI
└── scripts/                                   # Document & diagram generation scripts
    ├── docx_theme.py
    ├── generate_diagrams.py
    ├── generate_uc_us_docx.py
    └── generate_brd_docx.py
```

---

## Deliverables Tracker (Deadline: 23:59, 23 December 2026)

| # | Deliverable | Status | Location |
|---|---|---|---|
| 1 | Project Overview (`.pptx`, <= 10 slides + ROI) | Pending | `deliverables/01_Project_Overview/` |
| 2 | Business Requirements Document (`BRD.docx`) | **Done** | [`deliverables/02_BRD/H4B_Topic2_BRD_RevAssure_AI.docx`](./deliverables/02_BRD/H4B_Topic2_BRD_RevAssure_AI.docx) |
| 3 | Business Flow Diagram (As-Is & To-Be) | **Done** | [`deliverables/03_Business_Flow_Diagram/03_Business_Flow_Diagram.md`](./deliverables/03_Business_Flow_Diagram/03_Business_Flow_Diagram.md) |
| 4 | Use Cases & User Stories | **Done** | [`deliverables/04_Use_Cases_and_User_Stories/H4B_Topic2_Use_Cases_and_User_Stories.docx`](./deliverables/04_Use_Cases_and_User_Stories/H4B_Topic2_Use_Cases_and_User_Stories.docx) |
| 5 | Wireframe / UI Mockup | Pending | `deliverables/05_Wireframe_UI_Mockup/` |
| 6 | Sequence Diagram | Pending | `deliverables/06_Sequence_Diagram/` |
| 7 | API Specification | Pending | `deliverables/07_API_Specification/` |
| 8 | Prompt Engineering Document | Pending | `deliverables/08_Prompt_Engineering_Document/` |
| 9 | Source Code (GitHub + commit hash) | In Progress | [`mvp/`](./mvp/) (pending final freeze commit) |
| 10 | Technical & Testing README | **Done** | [`mvp/README.md`](./mvp/README.md) |
| 11 | Video Demo (3–5 min) | Pending | `deliverables/11_Video_Demo/` |
