# MediTrace: component documents

Every document is provided as **DOCX** (editable: add signatures, photos, change names) and **PDF** (ready to print).
They are generated from the live system by `docs/build/build.py`, so all query outputs, screenshots and numbers are real.

| Component | Marks | File | What it contains |
|---|---|---|---|
| 4: Test (SQL + NoSQL) **(redone)** | 20 | `Component_4_Test_SQL_NoSQL_Queries` | 12 MySQL + 7 MongoDB queries, each with its **real execution output**, expected result, a table of what changed from the earlier version, and viva Q&A |
| 6: Normalization | 10 | `Component_6_Normalization` | Functional dependencies of all 13 relations, UNF → 1NF → 2NF → 3NF → BCNF with real data rows, compliance table, viva Q&A |
| 7: Midterm report | 20 | `Component_7_Midterm_Report` | RVCE-format report: objectives and scope, SRS, ER diagram, relational schema, normalization and query report, DFD levels 0/1/2, architecture, progress |
| 8: Forms, security and validation | 10 | `Component_8_Forms_Security_Validation` | Tools used, security layers, validation rules for every form, screenshots of validation, GRANT script, viva Q&A |
| 9: Demo and draft report | 30 | `Component_9_Draft_Report` | Full draft report plus a 10-minute **demonstration script** (last chapter) |
| 10: Innovative experiment | 10 | `Component_10_Innovative_Experiment` | Societal concern, recent trends (blockchain, OCR/AI, geo-NoSQL), automation techniques, measured results |
| **Evaluation guide (7–11)** | — | `Evaluation_Guide_Components_7_to_11` | Every rubric row of Components 7–11 mapped to report sections, demo steps and viva points: bring it to each evaluation |
| 11: Demo and final report | 10 | `Component_11_Final_Report` | Final report in the prescribed RVCE format (cover, certificate, acknowledgement, abstract, TOC, list of figures, chapters 1–7, references, appendix of snapshots) |

**Final report in the department format** (built by `build/report_v2.py`, figures by `build/figures_v2.py` into `figures/v2/`):
- `MediTrace_Final_Report`: 32 pages following DBMS_Final_Report.docx (cover, certificate, acknowledgement, abstract, dotted contents and list of figures, Chapters 1–8, references, appendix with screenshots and the query map). Guide: Prof. Rahul Sajjan, Assistant Professor, CSE; 5th Semester, 2026-2027.

**Compact versions** (built by `build/compact.py`):
- `MediTrace_Report`: the full report in the RVCE format, 27 pages (cover to appendix), using the ER diagram, relational schema, UNF→3NF figures and DFDs.
- `MediTrace_Forms_Security_Validation`: forms, security and validation in 2 plain pages (no header, footer or cover details; one table per page; two validation screenshots), each form mapped to the tables it writes.

Supporting material:
- `figures/normalization/`: Figures 0–3 (UNF → 1NF → 2NF → 3NF schema diagrams with FK arrows), each titled for printing plus an untitled `_bare` copy used in the reports.
- `figures/`: ER diagram (Chen notation, with legend and the MongoDB collections), relational schema, DFD level 0/1/2, architecture (PNG and Graphviz `.dot` sources), UI screenshots, and query execution images.
- `../queries/component4/`: the query files, the runner, and the raw outputs (`output/*.txt`).

## Before you submit
1. Check the names, USNs, guide and semester on the cover and certificate pages (edit them in `build/docx_lib.py` and rebuild, or edit the DOCX directly).
2. Sign the certificate page after printing.
3. If your evaluator prefers MySQL Workbench / Compass screenshots, run the same queries there and paste the screenshots under each query. The outputs should match the ones shown.

## Schema changes from the Component 3 document (mention these in the viva)
The final schema is the one in `database/mysql/01_schema.sql`. Compared with the earlier ER/relational-map images:
- **STOCK_AUDIT**: `quantity_change` removed. It is derivable (new − old), so storing it broke 3NF; queries compute it. The table has its own `audit_id` key, and the earlier image wrongly linked *audited_by* to COUNTERFEIT_ALERT.
- **DONATION_REQUEST**: the request is for a `medicine_id` instead of a `listing_id`. The listing is chosen only in REDISTRIBUTION, which removes a redundant path.
- **SCHEDULE_RULE**: gains `min_shelf_life_days`, so the 30-day rule is data, not a constant.
- **USER_ACCOUNT.role**: now ADMIN / STAFF / INSPECTOR. What a user can do comes from ORGANIZATIONS.org_type, so it is not stored twice.
- **ORGANIZATIONS**: adds `wallet_address` (the custody wallet used on-chain). Location stays as latitude/longitude and is mirrored to MongoDB.
- **BATCH**: adds `registered_by` (R5 *registers*). **REDISTRIBUTION**: adds `transfer_id` (R18, 1:1 with the shipment).

- `ORGANIZATIONS.licence_no` is now `NULL UNIQUE`: it is filled in at step 2 of onboarding (MySQL allows several NULLs under a UNIQUE key). Inspectors cannot verify an organisation until licence and location are present.
- New MongoDB collections: `osm_places` (real OpenStreetMap facilities, 2dsphere), `osm_fetches` (24 h TTL cache of fetched areas) and `console_log` (audit of DB-terminal commands).

## Rebuild
```bash
python manage.py reset                                   # from backend/: fresh data
python ../queries/component4/run_component4.py           # re-run the test queries
node docs/build/render_query_outputs.js queries/component4/output/results.json docs/figures/component4
python docs/build/diagrams.py && python docs/build/build.py && python docs/build/compact.py
python docs/build/figures_v2.py && python docs/build/report_v2.py   # needs graphviz
```
(`build.py` needs python-docx, Pillow, LibreOffice (`soffice`) and poppler (`pdftotext`). `diagrams.py` needs Graphviz.)
