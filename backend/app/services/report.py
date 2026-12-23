from __future__ import annotations

from datetime import datetime
from pathlib import Path
import re

from fpdf import FPDF

_REPLACEMENTS = {
    "\u2014": "-",
    "\u2013": "-",
    "\u2022": "-",
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u20b9": "Rs ",
    "\u00b7": "|",
    "\u2026": "...",
    "\u0ca0": "",
    "\u00a0": " ",
}

_FONT_CANDIDATES = {
    "kn": [
        "/System/Library/Fonts/NotoSansKannada.ttc",
        "/Library/Fonts/NotoSansKannada-Regular.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansKannada-Regular.ttf",
    ],
    "hi": [
        "/System/Library/Fonts/Supplemental/Devanagari Sangam MN.ttc",
        "/Library/Fonts/NotoSansDevanagari-Regular.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
    ],
}

LABELS = {
    "en": {
        "title": "GRAM-SETU AI  ·  Feasibility Report",
        "subtitle": "From Assistance to Sustainability",
        "prepared_for": "Prepared for",
        "location": "Location",
        "generated": "Generated",
        "footer": "AI planning estimates only — not an official loan approval.",
        "page": "Page",
        "sections": {
            "profile": "1. Entrepreneur Profile",
            "location": "2. Geographical Location",
            "business": "3. Business Overview",
            "market": "4. Local Market Analysis",
            "population": "5. Population and Customer Analysis",
            "competitors": "6. Competitor Mapping",
            "gaps": "7. Market Gap Analysis",
            "recommendation": "8. Business Recommendation",
            "comparison": "8A. Side-by-Side Comparison of Selected Businesses",
            "swot": "9. SWOT Analysis",
            "pricing": "10. Product Pricing",
            "loan": "11. Estimated Investment & Loan Eligibility",
            "expenses": "12. Operational Expenses",
            "revenue": "13. Revenue & Profitability Projections",
            "breakeven": "14. Break-even Analysis",
            "risk": "15. Business Risk Assessment",
            "scheme": "16. Recommended Government Scheme",
            "repayment": "17. Quarterly Repayment Schedule",
            "final": "18. Final Recommendations",
            "disclaimer": "Disclaimer",
        },
        "metric": "Metric",
        "option": "Option",
        "yes": "Yes",
        "no": "No",
        "not_verified": "Not verified",
    },
    "kn": {
        "title": "GRAM-SETU AI  ·  ಸಾಧ್ಯತೆ ವರದಿ",
        "subtitle": "ಸಹಾಯದಿಂದ ಸ್ಥಿರತೆಗೆ",
        "prepared_for": "ತಯಾರಿಸಿದವರು",
        "location": "ಸ್ಥಳ",
        "generated": "ರಚಿಸಿದ ದಿನಾಂಕ",
        "footer": "AI ಯೋಜನಾ ಅಂದಾಜುಗಳು ಮಾತ್ರ — ಇದು ಅಧಿಕೃತ ಸಾಲ ಅನುಮೋದನೆ ಅಲ್ಲ.",
        "page": "ಪುಟ",
        "sections": {
            "profile": "1. ಉದ್ಯಮಿ ವಿವರ",
            "location": "2. ಭೌಗೋಳಿಕ ಸ್ಥಳ",
            "business": "3. ವ್ಯಾಪಾರ ಅವಲೋಕನ",
            "market": "4. ಸ್ಥಳೀಯ ಮಾರುಕಟ್ಟೆ ವಿಶ್ಲೇಷಣೆ",
            "population": "5. ಜನಸಂಖ್ಯೆ ಮತ್ತು ಗ್ರಾಹಕ ವಿಶ್ಲೇಷಣೆ",
            "competitors": "6. ಸ್ಪರ್ಧಿ ನಕ್ಷೆ",
            "gaps": "7. ಮಾರುಕಟ್ಟೆ ಅಂತರ ವಿಶ್ಲೇಷಣೆ",
            "recommendation": "8. ವ್ಯಾಪಾರ ಶಿಫಾರಸು",
            "comparison": "8A. ಆಯ್ಕೆ ಮಾಡಿದ ವ್ಯಾಪಾರಗಳ ಪಕ್ಕಾ-ಪಕ್ಕ ಹೋಲಿಕೆ",
            "swot": "9. SWOT ವಿಶ್ಲೇಷಣೆ",
            "pricing": "10. ಬೆಲೆ ಮಾರ್ಗದರ್ಶನ",
            "loan": "11. ಅಂದಾಜು ಹೂಡಿಕೆ ಮತ್ತು ಸಾಲ ಅರ್ಹತೆ",
            "expenses": "12. ನಿರ್ವಹಣಾ ವೆಚ್ಚಗಳು",
            "revenue": "13. ಆದಾಯ ಮತ್ತು ಲಾಭದ ಅಂದಾಜು",
            "breakeven": "14. ಬ್ರೇಕ್-ಈವನ್ ವಿಶ್ಲೇಷಣೆ",
            "risk": "15. ವ್ಯಾಪಾರ ಅಪಾಯ ಮೌಲ್ಯಮಾಪನ",
            "scheme": "16. ಶಿಫಾರಸು ಮಾಡಿದ ಸರ್ಕಾರಿ ಯೋಜನೆ",
            "repayment": "17. ತ್ರೈಮಾಸಿಕ ಮರುಪಾವತಿ ವೇಳಾಪಟ್ಟಿ",
            "final": "18. ಅಂತಿಮ ಶಿಫಾರಸುಗಳು",
            "disclaimer": "ಹಕ್ಕುತ್ಯಾಗ",
        },
        "metric": "ಅಳತೆ",
        "option": "ಆಯ್ಕೆ",
        "yes": "ಹೌದು",
        "no": "ಇಲ್ಲ",
        "not_verified": "ಪರಿಶೀಲಿಸಲಾಗಿಲ್ಲ",
    },
    "hi": {
        "title": "GRAM-SETU AI  ·  व्यवहार्यता रिपोर्ट",
        "subtitle": "सहायता से स्थिरता तक",
        "prepared_for": "तैयार किया गया",
        "location": "स्थान",
        "generated": "तारीख",
        "footer": "AI योजना अनुमान केवल — यह आधिकारिक ऋण स्वीकृति नहीं है।",
        "page": "पृष्ठ",
        "sections": {
            "profile": "1. उद्यमी प्रोफ़ाइल",
            "location": "2. भौगोलिक स्थान",
            "business": "3. व्यवसाय अवलोकन",
            "market": "4. स्थानीय बाज़ार विश्लेषण",
            "population": "5. जनसंख्या और ग्राहक विश्लेषण",
            "competitors": "6. प्रतिस्पर्धी मानचित्रण",
            "gaps": "7. बाज़ार अंतर विश्लेषण",
            "recommendation": "8. व्यवसाय अनुशंसा",
            "comparison": "8A. चयनित व्यवसायों की साथ-साथ तुलना",
            "swot": "9. SWOT विश्लेषण",
            "pricing": "10. मूल्य मार्गदर्शन",
            "loan": "11. अनुमानित निवेश और ऋण पात्रता",
            "expenses": "12. परिचालन व्यय",
            "revenue": "13. राजस्व और लाभ अनुमान",
            "breakeven": "14. ब्रेक-ईवन विश्लेषण",
            "risk": "15. व्यवसाय जोखिम मूल्यांकन",
            "scheme": "16. अनुशंसित सरकारी योजना",
            "repayment": "17. त्रैमासिक पुनर्भुगतान अनुसूची",
            "final": "18. अंतिम सिफारिशें",
            "disclaimer": "अस्वीकरण",
        },
        "metric": "मीट्रिक",
        "option": "विकल्प",
        "yes": "हाँ",
        "no": "नहीं",
        "not_verified": "सत्यापित नहीं",
    },
}


def _labels(lang: str) -> dict:
    return LABELS.get(lang, LABELS["en"])


def _unicode_font(lang: str) -> str | None:
    for p in _FONT_CANDIDATES.get(lang, []):
        if Path(p).exists():
            return p
    return None


def _sanitize(text: str, unicode_mode: bool = False) -> str:
    text = str(text)
    if unicode_mode:
        return text.replace("\u00a0", " ").replace("\u0ca0", "")
    for bad, good in _REPLACEMENTS.items():
        text = text.replace(bad, good)
    # Drop any remaining non-latin-1 characters (e.g. Indic scripts) for the
    # core-font PDF; everything else is already English.
    return re.sub(r"[^\x00-\xff]", "", text)


class ReportPDF(FPDF):
    def __init__(
        self,
        *args,
        lang: str = "en",
        labels: dict | None = None,
        unicode_font: str | None = None,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self.lang = lang
        self.labels = labels or _labels(lang)
        self.unicode_font_path = unicode_font
        self._body_font = "helvetica"
        if unicode_font:
            try:
                self.add_font("GSBody", "", unicode_font)
                self.add_font("GSBody", "B", unicode_font)
                self._body_font = "GSBody"
            except Exception:
                self._body_font = "helvetica"
                self.unicode_font_path = None

    @property
    def unicode_mode(self) -> bool:
        return self._body_font != "helvetica"

    def _font(self, style: str = "", size: float = 9.5) -> None:
        try:
            self.set_font(self._body_font, style, size)
        except Exception:
            self.set_font("helvetica", style, size)

    def cell(self, w=0, h=None, text="", *args, **kwargs):
        if h is None:
            h = 6
        return super().cell(
            w, h, _sanitize(str(text), self.unicode_mode), *args, **kwargs
        )

    def multi_cell(self, w=0, h=None, text="", *args, **kwargs):
        if h is None:
            h = 6
        return super().multi_cell(
            w, h, _sanitize(str(text), self.unicode_mode), *args, **kwargs
        )

    def header(self) -> None:
        self.set_fill_color(8, 107, 80)
        self.rect(0, 0, 210, 16, style="F")
        self._font("B", 11)
        self.set_text_color(255, 255, 255)
        self.set_xy(10, 4)
        self.cell(0, 8, self.labels["title"], align="L")
        self.set_xy(-70, 4)
        self._font("", 8)
        self.cell(60, 8, self.labels["subtitle"], align="R")
        self.set_text_color(28, 43, 38)
        self.ln(12)

    def footer(self) -> None:
        self.set_y(-14)
        self._font("", 7)
        self.set_text_color(120, 132, 126)
        self.cell(
            0,
            8,
            f"{self.labels['generated']} {datetime.now():%d %b %Y} · {self.labels['footer']} {self.labels['page']} {self.page_no()}/{{nb}}",
            align="C",
        )


def _section(pdf: ReportPDF, title: str) -> None:
    pdf.ln(3)
    pdf.set_fill_color(234, 245, 241)
    pdf.set_text_color(6, 74, 56)
    pdf._font("B", 11)
    pdf.cell(0, 8, f"  {title}", fill=True, new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(28, 43, 38)
    pdf._font("", 9.5)
    pdf.ln(1)


def _safe_multi_cell(pdf: ReportPDF, w: float, h: float, text: str) -> None:
    text = str(text or "")
    text = text.replace("\t", " ")
    text = _sanitize(text, pdf.unicode_mode)
    def _soften(token: str, limit: int = 40) -> str:
        if len(token) <= limit:
            return token
        return " ".join(token[i:i+limit] for i in range(0, len(token), limit))

    def _width(s: str) -> float:
        try:
            return pdf.get_string_width(s)
        except Exception:
            return len(s) * 2

    parts = []
    for raw in text.split(" "):
        token = _soften(raw)
        # hard-break pathological tokens with no spaces
        while _width(token) > max(10, w - 2) and len(token) > 10:
            cut = max(10, int(len(token) * (max(10, w - 2) / max(1, _width(token)))))
            parts.append(token[:cut])
            token = token[cut:]
        parts.append(token)
    safe = " ".join(parts).strip()
    try:
        pdf.multi_cell(w, h, safe)
    except Exception:
        # absolute fallback: render in chunks
        chunk = max(20, int(w / 2))
        for i in range(0, max(1, len(safe)), chunk):
            try:
                pdf.multi_cell(w, h, safe[i:i+chunk])
            except Exception:
                pdf.cell(w, h, safe[i:i+chunk], new_x="LMARGIN", new_y="NEXT")


def _body(pdf: ReportPDF, text: str) -> None:
    pdf._font("", 9.5)
    _safe_multi_cell(pdf, 0, 5.5, text)
    pdf.ln(1)


def _kv(pdf: ReportPDF, rows: list[tuple[str, str]]) -> None:
    pdf._font("", 9.5)
    for k, v in rows:
        pdf._font("B", 9.5)
        pdf.cell(62, 6, f"{k}", border="B")
        pdf._font("", 9.5)
        pdf.cell(0, 6, f"{v}", border="B", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)


def _money(v) -> str:
    try:
        return f"Rs {float(v):,.0f}"
    except (TypeError, ValueError):
        return "—"


def build_report(payload: dict, meta: dict) -> bytes:
    lang = (meta.get("language") or "en").lower()
    labels = _labels(lang)
    unicode_font = _unicode_font(lang) if lang != "en" else None
    effective_lang = lang if (unicode_font or lang == "en") else "en"
    if effective_lang != lang:
        labels = _labels("en")
    pdf = ReportPDF(
        orientation="P",
        unit="mm",
        format="A4",
        lang=effective_lang,
        labels=labels,
        unicode_font=unicode_font,
    )
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.alias_nb_pages()
    pdf.add_page()

    pdf.set_text_color(8, 107, 80)
    pdf._font("B", 18)
    pdf.multi_cell(0, 9, meta.get("title", labels["title"]))
    pdf.set_text_color(100, 117, 109)
    pdf._font("", 9)
    pdf.cell(
        0,
        6,
        f"{labels['prepared_for']}: {meta.get('user_name', 'Entrepreneur')}",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.cell(
        0,
        6,
        f"{labels['location']}: {meta.get('location', '—')}",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.cell(
        0,
        6,
        f"{labels['generated']}: {datetime.now():%d %b %Y, %H:%M}",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(2)
    S = labels["sections"]

    profile = payload.get("profile", {})
    _section(pdf, S["profile"])
    L = {
        "en": [
            "Full name",
            "Mobile",
            "State / District",
            "Block / Gram Panchayat",
            "Village",
            "Business experience",
            "Available margin capital",
        ],
        "kn": [
            "ಪೂರ್ಣ ಹೆಸರು",
            "ಮೊಬೈಲ್",
            "ರಾಜ್ಯ / ಜಿಲ್ಲೆ",
            "ತಾಲೂಕು / ಗ್ರಾ.ಪಂ.",
            "ಗ್ರಾಮ",
            "ವ್ಯಾಪಾರ ಅನುಭವ",
            "ಲಭ್ಯ ಬಂಡವಾಳ",
        ],
        "hi": [
            "पूरा नाम",
            "मोबाइल",
            "राज्य / जिला",
            "ब्लॉक / ग्राम पंचायत",
            "गाँव",
            "व्यवसाय अनुभव",
            "उपलब्ध पूंजी",
        ],
    }[pdf.lang if pdf.lang in ("en", "kn", "hi") else "en"]
    _kv(
        pdf,
        [
            (L[0], str(profile.get("full_name", meta.get("user_name", "—")))),
            (L[1], str(profile.get("mobile", "—"))),
            (L[2], f"{profile.get('state', '—')} / {profile.get('district', '—')}"),
            (
                L[3],
                f"{profile.get('block', '—')} / {profile.get('gram_panchayat', '—')}",
            ),
            (L[4], str(profile.get("village", "—"))),
            (L[5], str(profile.get("business_experience", "—"))),
            (L[6], _money(profile.get("available_capital"))),
        ],
    )

    location = payload.get("location", {})
    _section(pdf, S["location"])
    _body(
        pdf,
        f"{location.get('village', '')}, {location.get('block', '')}, "
        f"{location.get('district', '')}, {location.get('state', '')}. "
        f"Catchment radius analysed: {location.get('radius_km', '—')} km.",
    )

    business = payload.get("business", {})
    _section(pdf, S["business"])
    _body(
        pdf,
        business.get("description")
        or f"Proposed enterprise: {business.get('name', '—')}. "
        f"Category: {business.get('category', '—')}.",
    )

    market = payload.get("market", {})
    _section(pdf, S["market"])
    _kv(
        pdf,
        [
            ("Demand index (0-100)", str(market.get("demand_index", "—"))),
            ("Purchasing power index", str(market.get("purchasing_power_index", "—"))),
            ("Accessibility score", str(market.get("accessibility_score", "—"))),
            ("Mapped competitors", str(market.get("competitor_count", "—"))),
            ("Data source", str(market.get("data_source", "—"))),
            ("Confidence", str(market.get("confidence", "—"))),
        ],
    )

    _section(pdf, S["population"])
    pop = market.get("population_estimate", {})
    _kv(
        pdf,
        [
            (
                "Estimated population",
                f"{int(pop.get('population', 0)):,}" if pop.get("population") else "—",
            ),
            (
                "Estimated households",
                f"{int(pop.get('households', 0)):,}" if pop.get("households") else "—",
            ),
            ("Potential customers", f"{int(market.get('potential_customers', 0)):,}"),
            ("Estimate source", str(pop.get("source", "Demonstration estimate"))),
        ],
    )
    if pop.get("assumptions"):
        _body(pdf, f"Assumptions: {pop['assumptions']}")

    _section(pdf, S["competitors"])
    comps = payload.get("competitors", [])
    if comps:
        for c in comps[:20]:
            pdf.cell(
                0,
                5.5,
                f"- {c.get('name', 'Unnamed')} · {c.get('category', '')} · "
                f"{c.get('distance_km', '?')} km · {c.get('source', '')}",
                new_x="LMARGIN",
                new_y="NEXT",
            )
    else:
        _body(
            pdf,
            "No competitor listings available for this catchment (demonstration mode). "
            "An absent map listing is not proof that no competitor exists.",
        )
    _body(
        pdf,
        "Note: an absent map listing must be verified on the ground before investing.",
    )

    _section(pdf, S["gaps"])
    gaps = payload.get("gaps", [])
    if gaps:
        for g in gaps[:8]:
            _body(
                pdf,
                f"- {g.get('category_name', g.get('category'))}: supply {g.get('supply_listings', 0)} listing(s), "
                f"gap level {g.get('gap_level', '—')}.",
            )
    else:
        _body(pdf, "No significant supply gaps detected in the analysed category set.")

    rec = payload.get("recommendation", {})
    _section(pdf, S["recommendation"])
    _kv(
        pdf,
        [
            (
                "Recommended business",
                str(rec.get("business_name", business.get("name", "—"))),
            ),
            ("Opportunity score", f"{rec.get('opportunity_score', '—')} / 100"),
            ("Estimated investment", _money(rec.get("estimated_investment"))),
            ("Demand level", str(rec.get("demand_level", "—"))),
            ("Competition level", str(rec.get("competition_level", "—"))),
            ("Break-even period", f"{rec.get('break_even_months', '—')} months"),
        ],
    )
    if rec.get("reasoning"):
        _body(pdf, f"Why recommended: {rec['reasoning']}")

    comparison = payload.get("comparison", [])
    if len(comparison) > 1:
        _section(pdf, S["comparison"])
        names = [str(r.get("business_name", "Option")) for r in comparison]
        _body(
            pdf,
            (
                "ಆಯ್ಕೆ ಮಾಡಿದ ಆಯ್ಕೆಗಳ ಪಕ್ಕಾ-ಪಕ್ಕ ಹೋಲಿಕೆ: "
                if pdf.lang == "kn"
                else "चयनित विकल्पों की साथ-साथ तुलना: "
                if pdf.lang == "hi"
                else "Side-by-side comparison of selected options: "
            )
            + " vs ".join(names)
            + ".",
        )
        metric_w = 52
        col_w = max(40, min(65, int((190 - metric_w) / len(comparison))))
        headers = [labels["metric"]] + [n[:22] for n in names]
        widths = [metric_w] + [col_w] * len(comparison)
        pdf._font("B", 7.5)
        for i, (w, hdr) in enumerate(zip(widths, headers)):
            pdf.cell(w, 6, hdr, border=1, align="C" if i > 0 else "L")
        pdf.ln()
        row_labels = {
            "en": [
                "Opportunity score",
                "Category",
                "Estimated investment",
                "Monthly revenue",
                "Monthly expenses",
                "Monthly profit",
                "Break-even period",
                "Demand level",
                "Competition level",
                "Potential customers",
            ],
            "kn": [
                "ಅವಕಾಶ ಅಂಕ",
                "ವರ್ಗ",
                "ಅಂದಾಜು ಹೂಡಿಕೆ",
                "ಮಾಸಿಕ ಆದಾಯ",
                "ಮಾಸಿಕ ವೆಚ್ಚ",
                "ಮಾಸಿಕ ಲಾಭ",
                "ಬ್ರೇಕ್-ಈವನ್ ಅವಧಿ",
                "ಬೇಡಿಕೆ ಮಟ್ಟ",
                "ಸ್ಪರ್ಧೆ ಮಟ್ಟ",
                "ಸಂಭಾವ್ಯ ಗ್ರಾಹಕರು",
            ],
            "hi": [
                "अवसर स्कोर",
                "श्रेणी",
                "अनुमानित निवेश",
                "मासिक राजस्व",
                "मासिक व्यय",
                "मासिक लाभ",
                "ब्रेक-ईवन अवधि",
                "मांग स्तर",
                "प्रतिस्पर्धा स्तर",
                "संभावित ग्राहक",
            ],
        }.get(
            pdf.lang,
            [
                "Opportunity score",
                "Category",
                "Estimated investment",
                "Monthly revenue",
                "Monthly expenses",
                "Monthly profit",
                "Break-even period",
                "Demand level",
                "Competition level",
                "Potential customers",
            ],
        )
        rows = [
            (row_labels[0], lambda r: f"{r.get('opportunity_score', '—')} / 100"),
            (
                row_labels[1],
                lambda r: str(r.get("category", "—")).replace("_", " ").title(),
            ),
            (row_labels[2], lambda r: _money(r.get("estimated_investment"))),
            (row_labels[3], lambda r: _money(r.get("monthly_revenue"))),
            (row_labels[4], lambda r: _money(r.get("monthly_expenses"))),
            (row_labels[5], lambda r: _money(r.get("monthly_profit"))),
            (
                row_labels[6],
                lambda r: f"{r.get('break_even_months', '—')} "
                + (
                    "ತಿಂಗಳು"
                    if pdf.lang == "kn"
                    else "माह"
                    if pdf.lang == "hi"
                    else "months"
                ),
            ),
            (row_labels[7], lambda r: str(r.get("demand_level", "—")).title()),
            (row_labels[8], lambda r: str(r.get("competition_level", "—")).title()),
            (row_labels[9], lambda r: str(r.get("potential_customers", "—"))),
        ]
        pdf._font("", 7.5)
        for label, fn in rows:
            vals = [label] + [fn(r) for r in comparison]
            for i, (w, v) in enumerate(zip(widths, vals)):
                if i == 0:
                    pdf._font("B", 7.5)
                    pdf.cell(w, 6, v, border=1, align="L")
                    pdf._font("", 7.5)
                else:
                    pdf.cell(w, 6, str(v), border=1, align="C")
            pdf.ln()
        pdf.ln(1)
        for idx, row in enumerate(comparison, start=1):
            name = str(row.get("business_name", f"Option {idx}"))
            pdf._font("B", 9)
            pdf.cell(0, 6, f"{idx}. {name}", new_x="LMARGIN", new_y="NEXT")
            pdf._font("", 8.5)
            reasoning = row.get("reasoning")
            if reasoning:
                _safe_multi_cell(
                    pdf,
                    0,
                    4.8,
                    (
                        "ಕಾರണം: "
                        if pdf.lang == "kn"
                        else "कारण: "
                        if pdf.lang == "hi"
                        else "Why: "
                    )
                    + str(reasoning),
                )
            risks = row.get("risks") or []
            if risks:
                _safe_multi_cell(
                    pdf,
                    0,
                    4.8,
                    (
                        "ಅಪಾಯಗಳು: "
                        if pdf.lang == "kn"
                        else "जोखिम: "
                        if pdf.lang == "hi"
                        else "Risks: "
                    )
                    + "; ".join(str(x) for x in risks[:4]),
                )
            pricing = row.get("pricing") or {}
            if isinstance(pricing, dict) and pricing:
                sp = pricing.get("suggested_selling_price")
                gm = pricing.get("gross_margin_pct")
                parts = []
                if sp:
                    parts.append(
                        (
                            "നിർദ്ദേശിച്ച വില "
                            if pdf.lang == "kn"
                            else "सुझाया मूल्य "
                            if pdf.lang == "hi"
                            else "Suggested price "
                        )
                        + _money(sp)
                    )
                if gm:
                    parts.append(
                        (
                            "ಗ್ರಾಸ್ ಮಾರ್ಜಿನ್ "
                            if pdf.lang == "kn"
                            else "सकल मार्जिन "
                            if pdf.lang == "hi"
                            else "Gross margin "
                        )
                        + f"{gm}%"
                    )
                if parts:
                    _safe_multi_cell(pdf, 0, 4.8, " | ".join(parts))
            pdf.ln(0.5)

    _section(pdf, S["swot"])
    swot = payload.get("swot", {})
    for label in ("strengths", "weaknesses", "opportunities", "threats"):
        items = swot.get(label, [])
        if items:
            pdf._font("B", 9.5)
            pdf.cell(0, 5.5, label.capitalize(), new_x="LMARGIN", new_y="NEXT")
            pdf._font("", 9.5)
            for it in items:
                pdf.cell(0, 5.2, f"  - {it}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)

    pricing = payload.get("pricing", {})
    _section(pdf, S["pricing"])
    _kv(
        pdf,
        [
            ("Suggested selling price", _money(pricing.get("suggested_selling_price"))),
            ("Estimated unit cost", _money(pricing.get("estimated_unit_cost"))),
            ("Gross margin", f"{pricing.get('gross_margin_pct', '—')}%"),
            (
                "Competitor price range",
                str(pricing.get("competitor_price_range", "Not verified")),
            ),
        ],
    )
    _body(
        pdf,
        "Pricing is an AI-generated suggestion. Observed market prices are labelled separately when available.",
    )

    loan = payload.get("loan", {})
    _section(pdf, S["loan"])
    _kv(
        pdf,
        [
            ("Total project cost", _money(loan.get("project_cost"))),
            (
                "Beneficiary contribution (10%)",
                _money(loan.get("beneficiary_contribution")),
            ),
            ("Loan required", _money(loan.get("loan_required"))),
            ("Eligible scheme", str(loan.get("scheme", "—"))),
            ("Eligible loan (capped)", _money(loan.get("eligible_loan"))),
            (
                "Additional funding required",
                _money(loan.get("additional_funding_required")),
            ),
            ("Interest rate", f"{loan.get('interest_rate', '—')}% p.a."),
            (
                "Tenure / moratorium",
                f"{loan.get('tenure_years', '—')} years / {loan.get('moratorium_months', '—')} months",
            ),
        ],
    )
    for w in loan.get("warnings", []):
        _body(pdf, f"Warning: {w}")

    expenses = payload.get("expenses", {})
    _section(pdf, S["expenses"])
    for item in expenses.get("items", []):
        pdf.cell(100, 5.5, f"- {item.get('label')}", new_x="LMARGIN", new_y="NEXT")
        pdf.cell(0, 5.5, _money(item.get("amount")), new_x="LMARGIN", new_y="NEXT")
    _kv(
        pdf,
        [("Total monthly expenses", _money(expenses.get("total_monthly_expenses")))],
    )

    _section(pdf, S["revenue"])
    _kv(
        pdf,
        [
            ("Estimated monthly revenue", _money(rec.get("monthly_revenue"))),
            ("Estimated monthly expenses", _money(rec.get("monthly_expenses"))),
            ("Estimated monthly profit", _money(rec.get("monthly_profit"))),
            ("Annual profit estimate", _money((rec.get("monthly_profit") or 0) * 12)),
        ],
    )

    _section(pdf, S["breakeven"])
    _body(
        pdf,
        f"Estimated break-even period: {rec.get('break_even_months', '—')} months based on "
        "projected monthly profit against estimated investment. This is a planning estimate.",
    )

    _section(pdf, S["risk"])
    for r in rec.get("risks", []):
        _body(pdf, f"- {r}")

    _section(pdf, S["scheme"])
    _body(
        pdf,
        f"{loan.get('scheme', '—')} — beneficiary contributes 10%, the institution finances 90% "
        "subject to the scheme's maximum loan cap. This report does not constitute loan approval.",
    )

    schedule = payload.get("repayment", {})
    _section(pdf, S["repayment"])
    if schedule.get("rows"):
        pdf._font("B", 8)
        widths = [16, 30, 28, 26, 30, 30]
        headers = [
            "Period",
            "Opening",
            "Principal",
            "Interest",
            "Instalment",
            "Closing",
        ]
        for w, h in zip(widths, headers):
            pdf.cell(w, 6, h, border=1, align="C")
        pdf.ln()
        pdf._font("", 8)
        for row in schedule["rows"]:
            vals = [
                row.get("label", ""),
                _money(row.get("opening_balance")),
                _money(row.get("principal")),
                _money(row.get("interest")),
                _money(row.get("instalment")),
                _money(row.get("closing_balance")),
            ]
            for w, v in zip(widths, vals):
                pdf.cell(w, 5.5, str(v), border=1, align="C")
            pdf.ln()
        _kv(
            pdf,
            [
                ("Total interest", _money(schedule.get("total_interest"))),
                ("Total repayment", _money(schedule.get("total_repayment"))),
                ("Quarterly instalment", _money(schedule.get("quarterly_instalment"))),
            ],
        )
    else:
        _body(pdf, "No repayment schedule generated for this report.")

    _section(pdf, S["final"])
    for line in payload.get("final_recommendations", []):
        _body(pdf, f"- {line}")

    _section(pdf, S["disclaimer"])
    for src in payload.get("data_sources", []):
        _body(pdf, f"- {src}")
    _body(
        pdf,
        "All AI-generated recommendations, estimates and pricing are for planning support only. "
        "They are not official loan approvals or verified market statistics. Verify all figures "
        "with local authorities, surveys and the relevant financial institution before investing.",
    )

    return bytes(pdf.output())
