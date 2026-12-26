# Clinical Oncology & Precision Medicine Portal (EN / VI)

An evidence-based, bilingual (**English & Vietnamese**) clinical oncology reference and learning portal covering **19 major adult cancers across 5 clinical tracks**, integrating international guidelines (**NCCN, ESMO, WHO 5th Edition, ASCO, ELN, IMWG, BCLC, EAU, ESGO, ATA**) with **Vietnam Ministry of Health (MOH)** diagnostic/treatment decisions and **BHYT (Circular 20/2022/TT-BYT)** real-world practice.

- **Live Portal (English):** https://trangnguyencuoidong-debug.github.io/clinical-oncology-portal/
- **Live Portal (Vietnamese):** https://trangnguyencuoidong-debug.github.io/clinical-oncology-portal/vi/
- **Author:** Thanh-Thanh Thi Nguyen, MD, MSc

## 5 Clinical Oncology Tracks (19 Peer-Reviewed Bilingual Chapters)
1. **Track I — Neuro-Oncology:** Adult Diffuse Gliomas (*IDH*-Mutant & Glioblastoma)
2. **Track II — Hematologic Malignancies:** AML, ALL, Multiple Myeloma, Malignant Lymphomas (DLBCL & Hodgkin), Chronic Lymphocytic Leukemia (CLL / SLL)
3. **Track III — Gastrointestinal & HPB Oncology:** Gastric Cancer, Hepatocellular Carcinoma (HCC), Pancreatic Cancer (PDAC), Colorectal Cancer, Esophageal Cancer
4. **Track IV — Thoracic, Head & Neck Oncology:** Lung Cancer (NSCLC & SCLC), Nasopharyngeal Carcinoma (NPC), Thyroid Cancer
5. **Track V — Breast, Gynecologic & Genitourinary Oncology:** Breast Cancer, Cervical Cancer, Ovarian Cancer, Prostate Cancer, Renal Cell & Urothelial Carcinoma

## Local Build & Preview
```bash
pip install "mkdocs>=1.6,<2" "mkdocs-material>=9.5,<10" "pymdown-extensions>=10.7" "PyYAML>=6.0"
python build_site.py
python serve_site.py --port 8000
```

## Automated Deployment
Pushing to `main` triggers `.github/workflows/deploy-pages.yml`, which runs `python build_site.py` (`mkdocs build --strict` for both `mkdocs.yml` and `mkdocs.vi.yml`, verifying all 20 EN pages, 20 VI pages, and shared static assets) and deploys to GitHub Pages.
