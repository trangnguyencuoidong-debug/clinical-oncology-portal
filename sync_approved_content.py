#!/usr/bin/env python3
"""
Automated Approved-Content Ingestion & Portal Synchronization Pipeline
for Clinical Oncology & Precision Medicine Portal (EN & VI).

HARD PUBLICATION GATE:
- Strictly reads ../diseases/_index/pipeline_status.json (read-only).
- ONLY ingests ../diseases/<slug>/approved_en.md AND ../diseases/<slug>/approved_vi.md.
- NEVER ingests draft_*.md under any circumstance.
- Requires BOTH EN & VI files to exist AND have valid YAML frontmatter containing:
      review_status: "approved"
      reviewer_agent: "Agent-2-Professor"
- Synchronizes:
  1. docs/en/<track>/<slug>.md & docs/vi/<track>/<slug>.md
  2. published_manifest.json
  3. mkdocs.yml & mkdocs.vi.yml (nav: section)
  4. docs/shared/javascripts/study-progress.js (PUBLISHED_CHAPTERS)
  5. docs/en/index.md & docs/vi/index.md (Hero CTAs, KPI strip, 5-Track 18-Disease Roadmap)
"""

from __future__ import annotations

import datetime as dt
import html
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any

import yaml

PORTAL_ROOT = Path(__file__).resolve().parent
WORKSPACE_ROOT = PORTAL_ROOT.parent
DISEASES_DIR = WORKSPACE_ROOT / "diseases"
PIPELINE_STATUS_PATH = DISEASES_DIR / "_index" / "pipeline_status.json"

DOCS_EN = PORTAL_ROOT / "docs" / "en"
DOCS_VI = PORTAL_ROOT / "docs" / "vi"
STUDY_PROGRESS_JS = PORTAL_ROOT / "docs" / "shared" / "javascripts" / "study-progress.js"
MKDOCS_EN = PORTAL_ROOT / "mkdocs.yml"
MKDOCS_VI = PORTAL_ROOT / "mkdocs.vi.yml"
MANIFEST_PATH = PORTAL_ROOT / "published_manifest.json"

REQUIRED_REVIEW_STATUS = "approved"
REQUIRED_REVIEWER_AGENT = "Agent-2-Professor"

# Concise, evidence-grounded clinical scope summaries for all 18 roadmap cancers
DISEASE_DESCRIPTIONS: dict[str, dict[str, str]] = {
    "glioma": {
        "en": "WHO CNS5 integrated molecular taxonomy (IDH1/2, 1p/19q, CDKN2A/B, MGMT, TERT, EGFR), Stupp & INDIGO (vorasidenib) pathways, and neuro-oncology MDT care.",
        "vi": "Phân loại phân tử tích hợp WHO CNS5 (IDH1/2, 1p/19q, CDKN2A/B, MGMT, TERT, EGFR), phác đồ Stupp & INDIGO (vorasidenib) và hội chẩn đa chuyên khoa.",
    },
    "aml": {
        "en": "ELN 2022/2024 genetic risk stratification (NPM1, FLT3, IDH1/2, TP53, KMT2A), intensive vs. venetoclax-azacitidine regimens, MRD, and allo-HCT.",
        "vi": "Phân tầng nguy cơ di truyền ELN 2022/2024 (NPM1, FLT3, IDH1/2, TP53, KMT2A), hóa trị tích cực và venetoclax-azacitidine, MRD và ghép tế bào gốc đồng loại.",
    },
    "all": {
        "en": "Ph-positive and Ph-negative B/T-ALL immunophenotyping & genomics, pediatric-inspired regimens, TKIs, blinatumomab, inotuzumab, CAR-T, and CNS prophylaxis.",
        "vi": "Miễn dịch học và di truyền B/T-ALL (Ph+ và Ph-), phác đồ định hướng nhi khoa, thuốc ức chế TKI, blinatumomab, inotuzumab, CAR-T và dự phòng thần kinh trung ương.",
    },
    "multiple-myeloma": {
        "en": "IMWG & R2-ISS cytogenetic risk (t(4;14), del(17p), 1q+), quadruplet anti-CD38 induction, ASCT, maintenance, bispecific antibodies, and BCMA CAR-T.",
        "vi": "Tiêu chuẩn IMWG & R2-ISS di truyền tế bào (t(4;14), del(17p), 1q+), cảm ứng bộ bốn kháng CD38, ghép tự thân, duy trì, kháng thể đặc hiệu kép và BCMA CAR-T.",
    },
    "lymphoma": {
        "en": "Lugano PET-CT staging, DLBCL cell-of-origin & double-hit biology (R-CHOP, Pola-R-CHP, CAR-T) and classical Hodgkin lymphoma (ABVD, BrECADD, checkpoint blockade).",
        "vi": "Phân giai đoạn PET-CT Lugano, sinh học DLBCL & double-hit (R-CHOP, Pola-R-CHP, CAR-T) và u lympho Hodgkin kinh điển (ABVD, BrECADD, miễn dịch ức chế chốt).",
    },
    "cll": {
        "en": "iwCLL diagnostic & watch-and-wait criteria, TP53/del(17p) & IGHV risk stratification (CLL-IPI), continuous BTK inhibitors (acalabrutinib, zanubrutinib) vs. fixed-duration venetoclax combinations.",
        "vi": "Tiêu chuẩn chẩn đoán & theo dõi tích cực iwCLL, phân tầng nguy cơ TP53/del(17p) & IGHV (CLL-IPI), thuốc ức chế BTK liên tục (acalabrutinib, zanubrutinib) và phối hợp venetoclax thời hạn cố định.",
    },
    "gastric-cancer": {
        "en": "HER2, PD-L1 CPS, MSI/dMMR, and Claudin 18.2 biomarker testing; perioperative FLOT/D2 gastrectomy and first-line chemo-immunotherapy/targeted combinations.",
        "vi": "Xét nghiệm dấu ấn HER2, PD-L1 CPS, MSI/dMMR và Claudin 18.2; phẫu thuật D2 kèm FLOT chu phẫu và phối hợp hóa-miễn dịch/điều trị đích bước một.",
    },
    "liver-cancer-hcc": {
        "en": "BCLC staging, Child-Pugh/ALBI liver reserve, curative resection/ablation/transplant, TACE/TARE, and systemic atezolizumab-bevacizumab or durvalumab-tremelimumab.",
        "vi": "Phân giai đoạn BCLC, đánh giá chức năng gan Child-Pugh/ALBI, phẫu thuật/đốt nhiệt/ghép gan, TACE/TARE và điều trị toàn thân atezolizumab-bevacizumab hoặc STRIDE.",
    },
    "pancreatic-cancer": {
        "en": "Resectability criteria, germline/somatic BRCA1/2 & KRAS profiling, mFOLFIRINOX vs. NALIRIFOX/gemcitabine-nab-paclitaxel, and supportive biliary/pain management.",
        "vi": "Tiêu chí khả năng phẫu thuật, xét nghiệm BRCA1/2 & KRAS, phác đồ mFOLFIRINOX so với NALIRIFOX/gemcitabine-nab-paclitaxel và chăm sóc nâng đỡ đường mật/giảm đau.",
    },
    "colorectal-cancer": {
        "en": "Universal MMR/MSI, RAS/BRAF V600E, and HER2 testing; sidedness-guided systemic therapy, total neoadjuvant therapy (TNT) for rectal cancer, and ctDNA MRD.",
        "vi": "Xét nghiệm MMR/MSI, RAS/BRAF V600E và HER2; điều trị theo vị trí đại tràng phải/trái, điều trị tân bổ trợ toàn phần (TNT) ung thư trực tràng và ctDNA MRD.",
    },
    "esophageal-cancer": {
        "en": "Squamous cell vs. adenocarcinoma biology, CROSS/ESOPEC/CheckMate 577 multimodality pathways, and PD-L1/HER2-guided systemic therapy.",
        "vi": "Sinh học biểu mô vảy và biểu mô tuyến, lộ trình đa mô thức CROSS/ESOPEC/CheckMate 577 và điều trị toàn thân theo PD-L1/HER2.",
    },
    "lung-cancer": {
        "en": "Comprehensive NSCLC biomarker profiling (EGFR, ALK, ROS1, KRAS G12C, RET, MET, HER2, PD-L1), perioperative IO/TKIs, plasma ctDNA, and SCLC chemo-immunotherapy.",
        "vi": "Hồ sơ dấu ấn NSCLC toàn diện (EGFR, ALK, ROS1, KRAS G12C, RET, MET, HER2, PD-L1), TKI/miễn dịch chu phẫu, sinh thiết lỏng ctDNA và hóa-miễn dịch SCLC.",
    },
    "nasopharyngeal-cancer": {
        "en": "EBV DNA load biomarkers, IMRT precision radiotherapy, induction gemcitabine-cisplatin + concurrent chemoradiation, and PD-1 blockade in recurrent/metastatic NPC.",
        "vi": "Dấu ấn định lượng EBV DNA, xạ trị điều biến liều IMRT, hóa trị dẫn đầu gemcitabine-cisplatin kết hợp hóa xạ đồng thời và kháng PD-1 ở giai đoạn tái phát/di căn.",
    },
    "thyroid-cancer": {
        "en": "ATA risk stratification for differentiated, medullary (RET), and anaplastic (BRAF V600E) carcinomas; RAI-refractory TKIs (lenvatinib, selpercatinib, dabrafenib-trametinib).",
        "vi": "Phân tầng nguy cơ ATA cho ung thư tuyến giáp thể biệt hóa, thể tủy (RET) và thể không biệt hóa (BRAF V600E); thuốc đích kháng iod phóng xạ (lenvatinib, selpercatinib).",
    },
    "breast-cancer": {
        "en": "HR+/HER2-, HER2+ (including HER2-low), and TNBC pathways; CDK4/6i, ADCs (T-DXd, sacituzumab), PARP inhibitors, PI3K/AKT/ESR1 targeting, and germline BRCA.",
        "vi": "Phác đồ phân nhóm HR+/HER2-, HER2+ (gồm HER2-low) và bộ ba âm tính (TNBC); ức chế CDK4/6, ADC (T-DXd, sacituzumab), ức chế PARP, đích PI3K/AKT/ESR1 và BRCA.",
    },
    "cervical-cancer": {
        "en": "FIGO staging, HPV-driven biology, definitive chemoradiation + brachytherapy, KEYNOTE-A18/826 pembrolizumab, and tisotumab vedotin in recurrent disease.",
        "vi": "Phân giai đoạn FIGO, sinh học liên quan HPV, hóa xạ trị triệt căn kèm xạ trị áp sát, pembrolizumab (KEYNOTE-A18/826) và điều trị đích tái phát.",
    },
    "ovarian-cancer": {
        "en": "Primary vs. interval debulking surgery, germline/somatic BRCA1/2 & HRD testing, platinum-taxane + bevacizumab, PARP inhibitor maintenance, and FRα-targeted ADCs.",
        "vi": "Phẫu thuật giảm tối đa khối u, xét nghiệm BRCA1/2 & HRD, hóa trị platinum-taxane + bevacizumab, duy trì ức chế PARP và kháng thể liên hợp thuốc đích FRα.",
    },
    "prostate-cancer": {
        "en": "Risk-adapted localized management, doublet/triplet ARPI + ADT in mHSPC, HRR/BRCA PARP inhibitor combinations, PSMA radioligand therapy (Lu-177), and bone health.",
        "vi": "Điều trị giai đoạn khu trú theo nguy cơ, phác đồ bộ đôi/bộ ba ARPI + ADT ở mHSPC, phối hợp ức chế PARP (HRR/BRCA), xạ trị gắn đích PSMA (Lu-177) và bảo vệ xương.",
    },
    "renal-bladder-cancer": {
        "en": "IMDC-guided IO-IO / IO-TKI combinations in clear-cell RCC, HIF-2α inhibition, and enfortumab vedotin + pembrolizumab / FGFR-targeted care in urothelial carcinoma.",
        "vi": "Phối hợp IO-IO / IO-TKI theo thang điểm IMDC trong RCC tế bào sáng, ức chế HIF-2α và phác đồ enfortumab vedotin + pembrolizumab / đích FGFR trong ung thư biểu mô niệu.",
    },
}


def parse_yaml_frontmatter(text: str) -> tuple[dict[str, Any] | None, str]:
    """Parse leading YAML frontmatter delimited by --- lines."""
    match = re.match(r"\A---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n|\Z)", text, flags=re.DOTALL)
    if not match:
        return None, text
    raw_yaml = match.group(1)
    try:
        data = yaml.safe_load(raw_yaml)
    except yaml.YAMLError:
        return None, text
    if not isinstance(data, dict):
        return None, text
    body = text[match.end() :]
    return data, body


def validate_approved_file(file_path: Path) -> tuple[bool, dict[str, Any], str]:
    """
    Enforce the HARD PUBLICATION GATE on a single approved_{en,vi}.md file.
    Returns (is_approved, frontmatter_dict, reason_if_rejected).
    """
    if file_path.name not in ("approved_en.md", "approved_vi.md"):
        return False, {}, f"Disallowed filename (only approved_en.md/approved_vi.md allowed): {file_path.name}"

    if not file_path.is_file():
        return False, {}, "File not found"

    text = file_path.read_text(encoding="utf-8")
    meta, body = parse_yaml_frontmatter(text)
    if meta is None:
        return False, {}, "Missing or invalid YAML frontmatter"

    review_status = str(meta.get("review_status", "")).strip()
    reviewer_agent = str(meta.get("reviewer_agent", "")).strip()

    if review_status != REQUIRED_REVIEW_STATUS:
        return False, meta, f"review_status is {review_status!r} (expected {REQUIRED_REVIEW_STATUS!r})"

    if reviewer_agent != REQUIRED_REVIEWER_AGENT:
        return False, meta, f"reviewer_agent is {reviewer_agent!r} (expected {REQUIRED_REVIEWER_AGENT!r})"

    if len(body.strip()) < 100:
        return False, meta, "Approved body content is unexpectedly short (<100 chars)"

    return True, meta, "OK"


def replace_between_markers(content: str, start_marker: str, end_marker: str, replacement: str) -> str:
    """Deterministically replace text between exact start and end markers."""
    pattern = re.compile(
        re.escape(start_marker) + r".*?" + re.escape(end_marker),
        flags=re.DOTALL,
    )
    if not pattern.search(content):
        raise ValueError(f"Markers not found: {start_marker} ... {end_marker}")
    return pattern.sub(f"{start_marker}\n{replacement}\n{end_marker}", content, count=1)


def yaml_quote(text: str) -> str:
    """Safely double-quote a YAML scalar string."""
    return json.dumps(text, ensure_ascii=False)


def build_nav_yaml(
    tracks: list[dict[str, Any]],
    published_by_track: dict[str, list[dict[str, Any]]],
    lang: str,
) -> str:
    home_label = "Home" if lang == "en" else "Trang chủ"
    lines = ["nav:", f"  - {home_label}: index.md"]

    for track in tracks:
        track_id = track["id"]
        chapters = published_by_track.get(track_id, [])
        if not chapters:
            continue
        track_num = track["num"] if lang == "en" else track["num"].replace("Track", "Nhóm")
        track_title = track["title_en"] if lang == "en" else track["title_vi"]
        section_label = f"{track_num}. {track_title}"
        lines.append(f"  - {yaml_quote(section_label)}:")
        for ch in chapters:
            ch_title = ch["title_en"] if lang == "en" else ch["title_vi"]
            rel_md = f"{track_id}/{ch['slug']}.md"
            lines.append(f"      - {yaml_quote(ch_title)}: {rel_md}")

    return "\n".join(lines)


def build_hero_actions_html(published: list[dict[str, Any]], lang: str) -> str:
    if published:
        first = published[0]
        href = f"{first['track']}/{first['slug']}/"
        if lang == "en":
            primary_label = f"Open {html.escape(first['short_en'])} Chapter &rarr;"
            secondary_label = "Browse All 5 Oncology Tracks"
        else:
            primary_label = f"Đọc Chương {html.escape(first['short_vi'])} &rarr;"
            secondary_label = "Xem Toàn bộ 5 Nhóm bệnh"
        return (
            '    <div class="onc-hero__actions">\n'
            f'      <a class="onc-cta-primary" href="{href}">{primary_label}</a>\n'
            f'      <a class="onc-cta-secondary" href="#curriculum-roadmap">{secondary_label}</a>\n'
            "    </div>"
        )

    if lang == "en":
        return (
            '    <div class="onc-hero__actions">\n'
            '      <a class="onc-cta-primary" href="#curriculum-roadmap">Explore 5-Track Roadmap &darr;</a>\n'
            '      <a class="onc-cta-secondary" href="#clinical-standards">Evidence &amp; Review Standards</a>\n'
            "    </div>"
        )
    return (
        '    <div class="onc-hero__actions">\n'
        '      <a class="onc-cta-primary" href="#curriculum-roadmap">Khám phá Lộ trình 5 Nhóm bệnh &darr;</a>\n'
        '      <a class="onc-cta-secondary" href="#clinical-standards">Chuẩn Bằng chứng &amp; Thẩm định</a>\n'
        "    </div>"
    )


def build_kpi_strip_html(total_tracks: int, total_diseases: int, published_count: int, lang: str) -> str:
    if lang == "en":
        aria = "Oncology Curriculum Metrics"
        labels = (
            "Clinical Oncology Tracks",
            "Planned Major Cancers",
            "Peer-Reviewed Live Chapters",
            "Chapters Completed",
        )
    else:
        aria = "Chỉ số Chương trình Ung thư học"
        labels = (
            "Nhóm bệnh Ung thư Lâm sàng",
            "Bệnh lý Ung thư Trọng điểm",
            "Chương Đã Thẩm định Xuất bản",
            "Chương Đã Hoàn thành",
        )

    return "\n".join(
        [
            f'<section class="onc-kpi-grid" aria-label="{aria}">',
            '  <div class="onc-kpi-card">',
            f'    <span class="onc-kpi-value">{total_tracks}</span>',
            f'    <span class="onc-kpi-label">{labels[0]}</span>',
            "  </div>",
            '  <div class="onc-kpi-card">',
            f'    <span class="onc-kpi-value">{total_diseases}</span>',
            f'    <span class="onc-kpi-label">{labels[1]}</span>',
            "  </div>",
            '  <div class="onc-kpi-card onc-kpi-card--live">',
            f'    <span class="onc-kpi-value">{published_count}</span>',
            f'    <span class="onc-kpi-label">{labels[2]}</span>',
            "  </div>",
            '  <div class="onc-kpi-card onc-kpi-card--crimson">',
            f'    <span class="onc-kpi-value" data-onc-kpi="completed">0 / {published_count}</span>',
            f'    <span class="onc-kpi-label">{labels[3]}</span>',
            "  </div>",
            "</section>",
        ]
    )


def build_roadmap_html(
    tracks: list[dict[str, Any]],
    diseases: list[dict[str, Any]],
    published_slugs: set[str],
    lang: str,
) -> str:
    blocks: list[str] = []

    for track in tracks:
        track_id = track["id"]
        track_diseases = [d for d in diseases if d["track"] == track_id]
        live_in_track = sum(1 for d in track_diseases if d["slug"] in published_slugs)
        total_in_track = len(track_diseases)

        track_pill = track["num"] if lang == "en" else track["num"].replace("Track", "Nhóm")
        track_title = html.escape(track["title_en"] if lang == "en" else track["title_vi"])
        if lang == "en":
            count_text = f"{live_in_track} / {total_in_track} Live &middot; {total_in_track} {'Cancer' if total_in_track == 1 else 'Cancers'}"
        else:
            count_text = f"{live_in_track} / {total_in_track} Đã xuất bản &middot; {total_in_track} Bệnh lý"

        blocks.append(
            "\n".join(
                [
                    '<div class="onc-track-header">',
                    f'  <h3 class="onc-track-title"><span class="onc-track-pill">{html.escape(track_pill)}</span> {track_title}</h3>',
                    f'  <span class="onc-track-count">{count_text}</span>',
                    "</div>",
                ]
            )
        )

        card_lines = ['<div class="onc-disease-grid">']
        for d in track_diseases:
            slug = d["slug"]
            is_live = slug in published_slugs
            is_pilot = bool(d.get("pilot", False))
            pipeline_status = str(d.get("status", "QUEUED")).upper()
            title = html.escape(d["title_en"] if lang == "en" else d["title_vi"])
            desc = html.escape(
                DISEASE_DESCRIPTIONS.get(slug, {}).get(
                    lang,
                    "Comprehensive molecular pathology, NCCN/ESMO guidelines, and Vietnam clinical practice."
                    if lang == "en"
                    else "Giải phẫu bệnh phân tử, hướng dẫn NCCN/ESMO và thực hành lâm sàng tại Việt Nam.",
                )
            )

            if is_live:
                chapter_key = f"/{track_id}/{slug}"
                href = f"{track_id}/{slug}/"
                badge_text = "Peer-Reviewed Live" if lang == "en" else "Đã thẩm định"
                pilot_html = (
                    f'<span class="onc-badge onc-badge--pilot">{"Pilot Chapter" if lang == "en" else "Tiêu điểm"}</span>'
                    if is_pilot
                    else ""
                )
                done_label = "Completed ✓" if lang == "en" else "Đã học xong ✓"
                link_label = "Open Chapter" if lang == "en" else "Mở Chương"
                card_lines.extend(
                    [
                        f'  <article class="onc-disease-card onc-disease-card--live" data-onc-chapter="{chapter_key}">',
                        "    <div>",
                        '      <div class="onc-disease-top">',
                        f'        <span class="onc-badge onc-badge--live">{badge_text}</span>',
                        f"        {pilot_html}" if pilot_html else '        <span class="onc-chapter-done-chip">' + done_label + "</span>",
                        "      </div>",
                        f'      <h4 class="onc-disease-name">{title}</h4>',
                        f'      <p class="onc-disease-desc">{desc}</p>',
                        "    </div>",
                        "    <div>",
                        (
                            f'      <div class="onc-disease-meta"><span>NCCN &middot; ESMO &middot; WHO &middot; VN MOH</span><span class="onc-chapter-done-chip">{done_label}</span></div>'
                            if pilot_html
                            else '      <div class="onc-disease-meta"><span>NCCN &middot; ESMO &middot; WHO &middot; VN MOH</span></div>'
                        ),
                        f'      <a class="onc-disease-link" href="{href}">{link_label} <span>&rarr;</span></a>',
                        "    </div>",
                        "  </article>",
                    ]
                )
            else:
                is_drafting = pipeline_status in ("DRAFTING", "IN_REVIEW", "REVISING")
                card_cls = "onc-disease-card onc-disease-card--queued" + (" is-drafting" if is_drafting else "")
                if is_drafting:
                    badge_cls = "onc-badge onc-badge--drafting"
                    badge_text = "Active Peer-Review" if lang == "en" else "Đang biên soạn & Thẩm định"
                    bar_left = "Under Clinical Professor Audit" if lang == "en" else "Đang thẩm định chuyên môn"
                    bar_right = "Pilot" if (is_pilot and lang == "en") else ("Tiêu điểm" if is_pilot else "Queue")
                else:
                    badge_cls = "onc-badge onc-badge--queued"
                    badge_text = "In Pipeline" if lang == "en" else "Trong lộ trình"
                    bar_left = "Peer-Review Queue" if lang == "en" else "Hàng đợi thẩm định"
                    bar_right = "Upcoming" if lang == "en" else "Sắp ra mắt"

                pilot_html = (
                    f'<span class="onc-badge onc-badge--pilot">{"Pilot" if lang == "en" else "Tiêu điểm"}</span>'
                    if is_pilot
                    else ""
                )
                card_lines.extend(
                    [
                        f'  <article class="{card_cls}">',
                        "    <div>",
                        '      <div class="onc-disease-top">',
                        f'        <span class="{badge_cls}">{badge_text}</span>',
                        *(["        " + pilot_html] if pilot_html else []),
                        "      </div>",
                        f'      <h4 class="onc-disease-name">{title}</h4>',
                        f'      <p class="onc-disease-desc">{desc}</p>',
                        "    </div>",
                        "    <div>",
                        f'      <div class="onc-disease-status-bar" aria-disabled="true"><span>{bar_left}</span><span>{bar_right}</span></div>',
                        "    </div>",
                        "  </article>",
                    ]
                )

        card_lines.append("</div>")
        blocks.append("\n".join(card_lines))

    return "\n\n".join(blocks)


def update_study_progress_js(published: list[dict[str, Any]], total_diseases: int) -> None:
    content = STUDY_PROGRESS_JS.read_text(encoding="utf-8")
    chapter_paths = [f"/{ch['track']}/{ch['slug']}" for ch in published]
    chapters_json = json.dumps(chapter_paths, indent=2)
    # Indent lines cleanly inside the IIFE
    indented = "\n".join("  " + line for line in chapters_json.splitlines())
    replacement = (
        f"  const PUBLISHED_CHAPTERS = {indented.lstrip()};\n"
        f"  const TOTAL_PLANNED_DISEASES = {total_diseases};"
    )
    updated = replace_between_markers(
        content,
        "/* BEGIN AUTO-GENERATED CHAPTERS */",
        "/* END AUTO-GENERATED CHAPTERS */",
        replacement,
    )
    STUDY_PROGRESS_JS.write_text(updated, encoding="utf-8")


def update_homepage(
    index_path: Path,
    tracks: list[dict[str, Any]],
    diseases: list[dict[str, Any]],
    published: list[dict[str, Any]],
    lang: str,
) -> None:
    content = index_path.read_text(encoding="utf-8")
    published_slugs = {ch["slug"] for ch in published}

    content = replace_between_markers(
        content,
        "<!-- BEGIN AUTO-HERO-ACTIONS -->",
        "<!-- END AUTO-HERO-ACTIONS -->",
        build_hero_actions_html(published, lang),
    )
    content = replace_between_markers(
        content,
        "<!-- BEGIN AUTO-KPI-STRIP -->",
        "<!-- END AUTO-KPI-STRIP -->",
        build_kpi_strip_html(len(tracks), len(diseases), len(published), lang),
    )
    content = replace_between_markers(
        content,
        "<!-- BEGIN AUTO-ROADMAP -->",
        "<!-- END AUTO-ROADMAP -->",
        build_roadmap_html(tracks, diseases, published_slugs, lang),
    )
    index_path.write_text(content, encoding="utf-8")


def clean_stale_track_pages(track_ids: list[str], valid_rel_paths: set[str]) -> None:
    """Ensure no unapproved or stale disease markdown files linger inside docs/{en,vi}/<track>/."""
    for docs_root in (DOCS_EN, DOCS_VI):
        for track_id in track_ids:
            track_dir = docs_root / track_id
            if not track_dir.is_dir():
                continue
            for md_file in track_dir.glob("*.md"):
                rel = f"{track_id}/{md_file.name}"
                if rel not in valid_rel_paths:
                    md_file.unlink()
                    print(f"  [CLEAN] Removed stale unapproved file: {md_file.relative_to(PORTAL_ROOT)}")
            # Remove empty track directories to keep docs tree spotless
            if not any(track_dir.iterdir()):
                track_dir.rmdir()


def main() -> None:
    print("=" * 72)
    print("Clinical Oncology Portal — Approved Content Sync (HARD PUBLICATION GATE)")
    print("=" * 72)

    if not PIPELINE_STATUS_PATH.is_file():
        print(f"ERROR: Missing pipeline status file: {PIPELINE_STATUS_PATH}", file=sys.stderr)
        sys.exit(1)

    pipeline = json.loads(PIPELINE_STATUS_PATH.read_text(encoding="utf-8"))
    tracks: list[dict[str, Any]] = pipeline["tracks"]
    diseases: list[dict[str, Any]] = pipeline["diseases"]
    track_ids = [t["id"] for t in tracks]

    published: list[dict[str, Any]] = []
    queued: list[dict[str, Any]] = []
    published_by_track: dict[str, list[dict[str, Any]]] = {tid: [] for tid in track_ids}
    valid_rel_paths: set[str] = set()

    for d in diseases:
        slug = d["slug"]
        track = d["track"]
        disease_dir = DISEASES_DIR / slug
        approved_en = disease_dir / "approved_en.md"
        approved_vi = disease_dir / "approved_vi.md"

        en_ok, en_meta, en_reason = validate_approved_file(approved_en)
        vi_ok, vi_meta, vi_reason = validate_approved_file(approved_vi)

        if en_ok and vi_ok:
            # Copy approved EN & VI content into portal docs
            dst_en = DOCS_EN / track / f"{slug}.md"
            dst_vi = DOCS_VI / track / f"{slug}.md"
            dst_en.parent.mkdir(parents=True, exist_ok=True)
            dst_vi.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(approved_en, dst_en)
            shutil.copy2(approved_vi, dst_vi)

            valid_rel_paths.add(f"{track}/{slug}.md")
            chapter_record = {
                "slug": slug,
                "track": track,
                "path": f"{track}/{slug}",
                "title_en": str(en_meta.get("title", d["title_en"])),
                "title_vi": str(vi_meta.get("title", d["title_vi"])),
                "short_en": d["short_en"],
                "short_vi": d["short_vi"],
                "review_status": REQUIRED_REVIEW_STATUS,
                "reviewer_agent": REQUIRED_REVIEWER_AGENT,
                "reviewed_date": str(
                    en_meta.get("reviewed_date")
                    or en_meta.get("reviewed_at")
                    or vi_meta.get("reviewed_date")
                    or vi_meta.get("reviewed_at")
                    or ""
                ),
            }
            published.append(chapter_record)
            published_by_track.setdefault(track, []).append(chapter_record)
            print(f"  [LIVE]   {track}/{slug}  (EN+VI parity verified, reviewer={REQUIRED_REVIEWER_AGENT})")
        else:
            # Log gate status transparently (draft_*.md is strictly ignored)
            if approved_en.exists() or approved_vi.exists():
                print(
                    f"  [GATE]   {track}/{slug} BLOCKED — EN: {en_reason} | VI: {vi_reason}"
                )
            queued.append(
                {
                    "slug": slug,
                    "track": track,
                    "status": d.get("status", "QUEUED"),
                    "en_gate": en_reason,
                    "vi_gate": vi_reason,
                }
            )

    clean_stale_track_pages(track_ids, valid_rel_paths)

    # Update mkdocs.yml and mkdocs.vi.yml nav blocks
    en_cfg = MKDOCS_EN.read_text(encoding="utf-8")
    en_cfg = replace_between_markers(
        en_cfg,
        "# BEGIN AUTO-GENERATED NAV",
        "# END AUTO-GENERATED NAV",
        build_nav_yaml(tracks, published_by_track, "en"),
    )
    MKDOCS_EN.write_text(en_cfg, encoding="utf-8")

    vi_cfg = MKDOCS_VI.read_text(encoding="utf-8")
    vi_cfg = replace_between_markers(
        vi_cfg,
        "# BEGIN AUTO-GENERATED NAV",
        "# END AUTO-GENERATED NAV",
        build_nav_yaml(tracks, published_by_track, "vi"),
    )
    MKDOCS_VI.write_text(vi_cfg, encoding="utf-8")

    # Update study-progress.js
    update_study_progress_js(published, len(diseases))

    # Update EN & VI Homepages
    update_homepage(DOCS_EN / "index.md", tracks, diseases, published, "en")
    update_homepage(DOCS_VI / "index.md", tracks, diseases, published, "vi")

    # Write published_manifest.json
    manifest = {
        "portal_name_en": pipeline.get("portal_name_en", "Clinical Oncology & Precision Medicine Portal"),
        "portal_name_vi": pipeline.get("portal_name_vi", "Cổng Thông Tin Ung Thư Học Lâm Sàng & Y Học Chính Xác"),
        "synced_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "hard_gate": {
            "review_status": REQUIRED_REVIEW_STATUS,
            "reviewer_agent": REQUIRED_REVIEWER_AGENT,
            "bilingual_parity_required": True,
        },
        "total_tracks": len(tracks),
        "total_planned_diseases": len(diseases),
        "published_count": len(published),
        "queued_count": len(queued),
        "published_chapters": published,
        "queued_diseases": queued,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print("-" * 72)
    print(f"Summary: {len(published)} Published (Live EN+VI) | {len(queued)} Queued / In Pipeline | {len(diseases)} Total Planned")
    print(f"Manifest written: {MANIFEST_PATH.relative_to(PORTAL_ROOT)}")
    print("=" * 72)


if __name__ == "__main__":
    main()
