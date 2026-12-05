"""GRAM-SETU AI Advisor.

Uses Anthropic Claude when ANTHROPIC_API_KEY is configured, an
OpenAI-compatible endpoint when LLM_API_KEY is configured, and otherwise a
deterministic, multilingual rule-based advisor. API keys never leave the
server.
"""

from __future__ import annotations

import json
import logging

import httpx

from app.core.config import settings
from app.services import finance
from app.services.advisor_knowledge import build_system_prompt

logger = logging.getLogger(__name__)

SUGGESTIONS = {
    "en": [
        "What business suits ₹1 lakh capital in my village?",
        "Explain the Micro Finance vs Term Loan scheme.",
        "What is my quarterly repayment?",
        "How do I reduce my business risk?",
    ],
    "kn": [
        "ನನ್ನ ಊರಿನಲ್ಲಿ ₹1 ಲಕ್ಷ ಬಂಡವಾಳಕ್ಕೆ ಯಾವ ವ್ಯಾಪಾರ ಸರಿಯಾಗಿದೆ?",
        "ಮೈಕ್ರೋ ಫೈನಾನ್ಸ್ ಮತ್ತು ಟರ್ಮ್ ಲೋನ್ ಯೋಜನೆಗಳನ್ನು ವಿವರಿಸಿ.",
        "ನನ್ನ ತ್ರೈಮಾಸಿಕ ಮರುಪಾವತಿ ಎಷ್ಟು?",
        "ನನ್ನ ವ್ಯಾಪಾರ ಅಪಾಯವನ್ನು ಹೇಗೆ ಕಡಿಮೆ ಮಾಡುವುದು?",
    ],
    "hi": [
        "मेरे गाँव में ₹1 लाख पूंजी के लिए कौन सा व्यवसाय उपयुक्त है?",
        "माइक्रो फाइनेंस और टर्म लोन योजना समझाएं।",
        "मेरी त्रैमासिक किस्त कितनी है?",
        "मैं अपना व्यवसाय जोखिम कैसे कम करूँ?",
    ],
}


def _fmt(value: float | int | None) -> str:
    if value is None:
        return "—"
    return f"₹{value:,.0f}"


def _intent(message: str) -> str:
    text = message.lower()
    if any(k in text for k in ("guarantee", "approval", "approve", "sanction", "ಖಾತರಿ", "अनुमोद", "गारंटी", "स्वीकृति")):
        return "guarantee"
    if any(k in text for k in ("what is gram", "what is this app", "about gram", "how to use", "help", "guide", "feature", "step", "how does", "ಗ್ರಾಮ್-ಸೇತು", "ಈ ಅಪ್ಲಿಕೇಶನ್", "ಹೇಗೆ ಬಳಸು", "ग्राम-सेतु", "इस ऐप", "कैसे उपयोग")):
        return "about"
    if any(k in text for k in ("scheme", "yojana", "ಯೋಜನೆ", "योजना", "eligib", "ಅರ್ಹತೆ", "अर्हता", "पात्रता", "subsidy", "ಸಬ್ಸಿಡಿ", "सब्सिडी")):
        return "scheme"
    if any(k in text for k in ("loan", "emi", "repay", "instal", "quarter", "ಮರುಪಾವತಿ", "ಕಿಸ್ತ", "किस्त", "ऋण", "लोन", "interest", "ಬಡ್ಡಿ", "ब्याज")):
        return "loan"
    if any(k in text for k in ("competitor", "competition", "ಸ್ಪರ್ಧ", "प्रतिस्पर्ध", "saturation", "shop near", "nearby shop")):
        return "competition"
    if any(k in text for k in ("risk", "swot", "ಅಪಾಯ", "जोखिम", "threat", "loss", "fail")):
        return "risk"
    if any(k in text for k in ("market", "demand", "population", "ಮಾರುಕಟ್ಟೆ", "बाज़ार", "मांग", "customer", "ಗ್ರಾಹಕ", "ग्राहक")):
        return "market"
    if any(k in text for k in ("business", "ವ್ಯಾಪಾರ", "व्यवसाय", "opportunit", "recommend", "start", "idea", "ಉದ್ಯಮ", "व्यापार", "आइडिया")):
        return "business"
    return "general"


def _guarantee(language: str) -> str:
    if language == "kn":
        return (
            "**ನೇರ ಉತ್ತರ:** ಇಲ್ಲ. ನಾನು ಸಾಲಕ್ಕೆ ಖಾತರಿ ನೀಡಲಾರೆ; AI ಶಿಫಾರಸು ಅಧಿಕೃತ ಸಾಲ ಅನುಮೋದನೆ ಅಲ್ಲ.\n\n"
            "**ವಿಶ್ಲೇಷಣೆ:** ಅರ್ಹತೆ ನಿಮ್ಮ ಬಂಡವಾಳ, ಯೋಜನಾ ಮಿತಿ, ಸಂಸ್ಥೆಯ ಮೌಲ್ಯಮಾಪನ ಮತ್ತು ದಾಖಲೆ ಪರಿಶೀಲನೆಯನ್ನು ಅವಲಂಬಿಸಿದೆ. GRAM-SETU AI ಕೇವಲ ಯೋಜನಾ ಅಂದಾಜು ನೀಡುತ್ತದೆ.\n\n"
            "**ಪ್ರಾಯೋಗಿಕ ಉದಾಹರಣೆ:** ಒಂದೇ ಬಂಡವಾಳವಿರುವ ಇಬ್ಬರಿಗೂ ಮರುಪಾವತಿ ಸಾಮರ್ಥ್ಯ ಮತ್ತು ಸಾಲ ಇತಿಹಾಸದ ಕಾರಣ ಬೇರೆ ಬೇರೆ ನಿರ್ಧಾರ ಬರಬಹುದು.\n\n"
            "**ಶಿಫಾರಸು ಮಾಡಿದ ಕ್ರಮ:** ಕ್ಯಾಲ್ಕುಲೇಟರ್‌ನಲ್ಲಿ ಯೋಜಿಸಿ, ನಂತರ ಬ್ಯಾಂಕ್ ಅಥವಾ ಅಧಿಕೃತ ಪೋರ್ಟಲ್ ಮೂಲಕ ಅರ್ಜಿ ಸಲ್ಲಿಸಿ.\n\n"
            "**ಮುಖ್ಯ ಅಪಾಯಗಳು:** ಖಾತರಿ ಅನುಮೋದನೆ ಹೇಳುವ ಯಾರಿಗೂ ಹಣ ಕೊಡಬೇಡಿ; ಎಲ್ಲ ಶುಲ್ಕ ಮತ್ತು ಬಡ್ಡಿಯನ್ನು ಲಿಖಿತವಾಗಿ ದೃಢೀಕರಿಸಿ."
        )
    if language == "hi":
        return (
            "**सीधा उत्तर:** नहीं। मैं ऋण की गारंटी नहीं दे सकता; AI सुझाव आधिकारिक ऋण स्वीकृति नहीं है।\n\n"
            "**विश्लेषण:** पात्रता आपकी पूंजी, योजना सीमा, संस्थान के मूल्यांकन और दस्तावेज़ सत्यापन पर निर्भर है। GRAM-SETU AI केवल योजना अनुमान देता है।\n\n"
            "**व्यावहारिक उदाहरण:** एक ही पूंजी वाले दो उद्यमियों को पुनर्भुगतान क्षमता और क्रेडिट इतिहास के कारण अलग निर्णय मिल सकता है।\n\n"
            "**अनुशंसित कदम:** कैलकुलेटर से योजना बनाएं, फिर बैंक या आधिकारिक पोर्टल से आवेदन करें।\n\n"
            "**महत्वपूर्ण जोखिम:** गारंटीकृत स्वीकृति का दावा करने वाले को पैसे न दें; सभी शुल्क और ब्याज लिखित में पुष्टि करें।"
        )
    return (
        "**Direct answer:** No. I cannot guarantee a loan, and an AI recommendation is not an official loan approval.\n\n"
        "**Relevant analysis:** Eligibility depends on your margin capital, scheme limits, the institution's assessment and document verification. GRAM-SETU AI only provides planning estimates.\n\n"
        "**Practical example:** Two entrepreneurs with the same capital can receive different decisions because lenders assess repayment capacity and credit history.\n\n"
        "**Recommended action:** Use the calculator to plan, then apply through your bank or the official scheme portal and confirm terms with the institution.\n\n"
        "**Important risks:** Do not pay anyone who promises guaranteed approval. Confirm all fees and interest in writing."
    )


def _rule_based(message: str, language: str, context: dict) -> str:
    capital = context.get("available_capital")
    location = context.get("location") or None
    intent = _intent(message)
    contribution = 0.10
    calc = None
    if isinstance(capital, (int, float)) and capital > 0:
        calc = finance.calculate_loan(float(capital), contribution)
        if calc.get("eligible_loan"):
            try:
                from datetime import date

                schedule = finance.build_repayment_schedule(
                    calc["eligible_loan"],
                    calc["interest_rate"],
                    calc["tenure_years"],
                    calc["moratorium_months"],
                    date.today(),
                )
                calc["quarterly_instalment"] = schedule["quarterly_instalment"]
                calc["moratorium_periods"] = schedule["moratorium_periods"]
            except Exception:  # noqa: BLE001 - keep the eligibility answer usable
                pass

    if intent == "guarantee" or any(k in message.lower() for k in ("guarantee", "approval", "approve", "sanction", "ಖಾತರಿ", "अनुमोद", "गारंटी", "स्वीकृति")):
        return _guarantee(language)

    if language == "kn":
        return _kn(intent, calc, location, context)
    if language == "hi":
        return _hi(intent, calc, location, context)
    return _en(intent, calc, location, context)


def _market_facts(context: dict) -> dict:
    market = context.get("market") or {}
    return {
        "count": market.get("competitor_count"),
        "demand": market.get("demand_index"),
        "population": market.get("population"),
        "source": market.get("data_source"),
        "confidence": market.get("confidence"),
        "is_demo": market.get("is_demo"),
    }


def _recommendation_lines(context: dict, language: str = "en", limit: int = 3) -> list[str]:
    labels = {
        "en": ("Business option", "score", "investment", "projected profit"),
        "kn": ("ವ್ಯಾಪಾರ ಆಯ್ಕೆ", "ಅಂಕ", "ಹೂಡಿಕೆ", "ಅಂದಾಜು ಲಾಭ"),
        "hi": ("व्यवसाय विकल्प", "स्कोर", "निवेश", "अनुमानित लाभ"),
    }
    fallback, score_l, inv_l, profit_l = labels.get(language, labels["en"])
    lines = []
    for r in (context.get("top_recommendations") or [])[:limit]:
        name = r.get("business") or fallback
        score = r.get("score")
        profit = r.get("monthly_profit")
        investment = r.get("estimated_investment")
        bits = [name]
        if isinstance(score, (int, float)):
            bits.append(f"{score_l} {score:.0f}/100")
        if isinstance(investment, (int, float)):
            bits.append(f"{inv_l} {_fmt(investment)}")
        if isinstance(profit, (int, float)):
            bits.append(f"{profit_l} {_fmt(profit)}/month" if language == "en" else f"{profit_l} {_fmt(profit)}")
        lines.append(" — ".join(bits))
    return lines


def _estimate_note(facts: dict, language: str = "en") -> str:
    if facts.get("is_demo"):
        return {
            "en": "This uses demonstration/estimated data, not verified statistics.",
            "kn": "ಇದು ಪ್ರದರ್ಶನ/ಅಂದಾಜು ಮಾಹಿತಿ; ಪರಿಶೀಲಿತ ಅಂಕಿಅಂಶವಲ್ಲ.",
            "hi": "यह प्रदर्शन/अनुमान डेटा है, सत्यापित आंकड़ा नहीं।",
        }.get(language, "This uses demonstration/estimated data, not verified statistics.")
    if facts.get("source"):
        return {
            "en": f"Data source: {facts['source']}. Treat figures as estimates unless verified locally.",
            "kn": f"ಮಾಹಿತಿ ಮೂಲ: {facts['source']}. ಸ್ಥಳೀಯವಾಗಿ ಪರಿಶೀಲಿಸುವವರೆಗೆ ಅಂದಾಜು ಎಂದು ಪರಿಗಣಿಸಿ.",
            "hi": f"डेटा स्रोत: {facts['source']}. स्थानीय सत्यापन तक अनुमान मानें.",
        }.get(language, f"Data source: {facts['source']}. Treat figures as estimates unless verified locally.")
    return {
        "en": "Figures are estimates; verify them locally before investing.",
        "kn": "ಅಂಕಿಅಂಶಗಳು ಅಂದಾಜು; ಹೂಡಿಕೆಗೆ ಮೊದಲು ಸ್ಥಳೀಯವಾಗಿ ಪರಿಶೀಲಿಸಿ.",
        "hi": "आंकड़े अनुमान हैं; निवेश से पहले स्थानीय सत्यापन करें।",
    }.get(language, "Figures are estimates; verify them locally before investing.")


def _en(intent: str, calc: dict | None, location: str | None, context: dict) -> str:
    place = location or "your location"
    facts = _market_facts(context)
    missing_capital = "I do not have your available margin capital, so I cannot calculate a reliable project cost or loan."

    if intent == "loan":
        if not calc:
            return (
                f"**Direct answer:** {missing_capital}\n\n"
                f"**Relevant analysis:** Loan eligibility depends on your margin capital, the 10% beneficiary contribution and the scheme caps. I will not guess these figures.\n\n"
                "**Recommended action:** Update your available margin capital in Profile & Settings, then ask again or open the Smart Financial Calculator.\n\n"
                "**Important risks:** Do not commit to a loan based on unverified figures. Confirm the scheme terms with your institution."
            )
        lines = [
            f"**Direct answer:** With {_fmt(calc['available_margin'])} margin capital, your estimated project cost is {_fmt(calc['project_cost'])} (10% beneficiary contribution, 90% institutional loan).",
            "",
            f"**Relevant analysis:** Eligible scheme: {calc['scheme'] or 'none within the supported limits'}. Loan required: {_fmt(calc['loan_required'])}. Eligible loan (capped): {_fmt(calc['eligible_loan'])}. Additional funding needed: {_fmt(calc['additional_funding_required'])}.",
        ]
        if calc.get("interest_rate"):
            line = (
                f"Interest {calc['interest_rate']}% per year, tenure {calc['tenure_years']} years, "
                f"moratorium {calc['moratorium_months']} months."
            )
            if calc.get("quarterly_instalment"):
                line += f" Estimated quarterly instalment after moratorium: {_fmt(calc['quarterly_instalment'])}."
            lines.append(line)
        lines += [
            "",
            f"**Practical example:** For a {_fmt(calc['project_cost'])} plan in {place}, the beneficiary contributes about {_fmt(calc['beneficiary_contribution'])} and the institution funds the rest, subject to scheme caps.",
            "",
            "**Recommended action:** Open the Loan Repayment Planner to review the full quarterly schedule and affordability before applying.",
            "",
            "**Important risks:** This is a planning estimate, not a loan approval. Moratorium interest still accrues and is never waived.",
        ]
        if calc.get("warnings"):
            lines.append("")
            lines.append("Warnings: " + " ".join(calc["warnings"]))
        return "\n".join(lines)

    if intent == "about":
        return (
            "**Direct answer:** GRAM-SETU AI is a rural entrepreneurship planning platform (advisory only, not a bank or loan-approval authority).\n\n"
            "**Relevant analysis:**\n"
            "• Market Intelligence — analyses your village (5–10 km): population/demand estimates, mapped competitors, and data confidence/source labels.\n"
            "• Business Opportunity Recommendations — ranks local business ideas by score, investment, demand, competition and projected monthly profit.\n"
            "• Smart Financial Calculator — uses your margin capital (10% contribution) to estimate project cost, eligible scheme, eligible loan and warnings.\n"
            "• Loan Repayment Planner — quarterly schedule with moratorium and total payable.\n"
            "• AI Advisor — answers questions using your saved profile, market and loan context in English, Kannada or Hindi.\n"
            "• Profile & Settings — set village/gram panchayat/block/district/state, capital, experience and category so advice is personalised.\n\n"
            "**Practical example:** Add your village and ₹1,00,000 capital in Profile, run 'Analyse My Village', then ask me which option fits and what the quarterly instalment would be.\n\n"
            "**Recommended action:** Tell me your village, available capital and the kind of business you are considering, or ask about any feature (market, competitors, schemes, repayment, risks).\n\n"
            "**Important risks:** Market numbers are estimates/demo data where verified sources are unavailable. Loan outputs are planning estimates, not official approval."
        )

    if intent == "scheme":
        return (
            "**Direct answer:** GRAM-SETU AI routes you to one of two government-linked schemes based on project cost.\n\n"
            "**Relevant analysis:**\n"
            "• Micro Finance Scheme — project cost up to ₹1,40,000, loan up to ₹1,25,000, 6.5% annual interest, 3-year tenure, 3-month moratorium.\n"
            "• Term Loan Scheme — project cost above ₹1,40,000 up to ₹50,00,000, loan up to ₹45,00,000, 8% annual interest, 7-year tenure, 6-month moratorium.\n\n"
            "Both assume a 10% beneficiary contribution. If the required loan exceeds the cap, only the capped amount is eligible.\n\n"
            "**Recommended action:** Enter your margin capital in the Smart Financial Calculator to see your exact eligible scheme and amount.\n\n"
            "**Important risks:** Scheme limits and interest rates can change. Confirm current terms with your bank or institution."
        )

    if intent == "competition":
        if facts["count"] is None:
            return (
                "**Direct answer:** I do not have a verified competitor count for your location, and I will not invent one.\n\n"
                "**Relevant analysis:** Competition depends on how many similar shops operate in your 5–10 km catchment and how easily customers can reach them.\n\n"
                "**Recommended action:** Run a village market analysis, then open Competitor Mapping to see mapped listings and distances. A field visit to count and categorise nearby shops will make the estimate more reliable.\n\n"
                "**Important risks:** Underestimating competitors can lead to over-investment and price wars; overestimating can hide a viable underserved segment."
            )
        demand = facts["demand"]
        population = facts["population"]
        analysis = [
            f"• Mapped competitor listings in the latest analysis: {facts['count']}.",
        ]
        if isinstance(demand, (int, float)):
            analysis.append(f"• Demand index: {demand:.1f}/100 (estimated signal).")
        if isinstance(population, (int, float)):
            analysis.append(f"• Catchment population estimate: {population:,.0f}.")
        analysis.append("• " + _estimate_note(facts))
        return (
            f"**Direct answer:** Your latest analysis mapped {facts['count']} competitor listing(s) around {place}.\n\n"
            "**Relevant analysis:**\n" + "\n".join(analysis) + "\n\n"
            "**Practical example:** If several shops sell the same product but none offers delivery, repairs, bulk packs or reliable opening hours, that gap can become your differentiation.\n\n"
            "**Recommended action:** Visit the nearby competitors, note their prices, products and busy hours, then target one underserved segment rather than competing only on price. Open Competitor Mapping for mapped distance details.\n\n"
            "**Important risks:** A low competitor count can mean low demand rather than an open market. New entrants may also copy your offer and compress margins."
        )

    if intent == "business":
        recs = _recommendation_lines(context, "en")
        if recs:
            return (
                "**Direct answer:** Based on your latest local analysis, the strongest options are:\n"
                + "\n".join(f"{i + 1}. {line}" for i, line in enumerate(recs))
                + "\n\n**Relevant analysis:** These scores combine location demand, mapped competition and capital fit. "
                + _estimate_note(facts)
                + "\n\n**Practical example:** Compare the top two options on start-up cost, daily customers needed and your own experience before choosing one.\n\n"
                "**Recommended action:** Open Business Opportunity Recommendations to compare details, then validate demand with a field visit and 10–15 customer conversations.\n\n"
                "**Important risks:** Demand and competition are estimates. Keep working capital for 2–3 months and avoid investing everything before testing demand."
            )
        if calc:
            return (
                f"**Direct answer:** With {_fmt(calc['available_margin'])} of margin capital in {place}, your estimated project cost is {_fmt(calc['project_cost'])}.\n\n"
                "**Relevant analysis:** Your capital supports this project size, but the best business still depends on local demand, competition and your experience. I do not have a ranked local analysis yet.\n\n"
                "**Practical example:** A grocery or service business may need different working capital and daily sales to break even at the same investment level.\n\n"
                "**Recommended action:** Run 'Analyse My Village' to generate scored business recommendations with demand, competition and break-even estimates.\n\n"
                "**Important risks:** Do not choose a business from capital alone. Validate footfall, competitor pricing and supplier reliability first."
            )
        return (
            f"**Direct answer:** {missing_capital} I also need your location to assess demand and competition.\n\n"
            "**Relevant analysis:** Business fit depends on catchment population, spending patterns, existing competitors and your experience.\n\n"
            "**Recommended action:** Complete your village and margin capital in Profile & Settings, then run a market analysis.\n\n"
            "**Important risks:** Advice without local data can lead to the wrong business or an unaffordable loan."
        )

    if intent == "risk":
        return (
            "**Direct answer:** Rural businesses face demand seasonality, working-capital gaps, input-price volatility, supply disruption and local competition.\n\n"
            "**Relevant analysis:** These risks matter more when a large share of your capital is borrowed and repayment starts after a short moratorium.\n\n"
            "**Practical example:** Keep 2–3 months of operating costs aside so one weak season does not force you to miss a quarterly instalment.\n\n"
            "**Recommended action:** Build a simple cash-flow plan, diversify distribution channels, join SHG/cooperative networks and validate demand before investing.\n\n"
            "**Important risks:** Even a profitable business can fail from timing mismatches between cash inflow and loan repayment."
        )

    if intent == "market":
        if facts["count"] is None and facts["demand"] is None:
            return (
                "**Direct answer:** I do not have a market analysis for your location yet, so I cannot quote demand, population or competitor numbers.\n\n"
                "**Relevant analysis:** A 5–10 km catchment analysis covers population, purchasing power, competitors and demand gaps.\n\n"
                "**Recommended action:** Open Hyperlocal Market Intelligence and analyse your village. Where verified data is unavailable, estimates are labelled with source and confidence.\n\n"
                "**Important risks:** Generic market advice can be misleading; local conditions vary widely."
            )
        bits = []
        if isinstance(facts["demand"], (int, float)):
            bits.append(f"demand index {facts['demand']:.1f}/100")
        if isinstance(facts["population"], (int, float)):
            bits.append(f"population estimate {facts['population']:,.0f}")
        if facts["count"] is not None:
            bits.append(f"{facts['count']} mapped competitor listing(s)")
        return (
            "**Direct answer:** Your latest analysis shows " + ", ".join(bits) + ".\n\n"
            f"**Relevant analysis:** {_estimate_note(facts)} Confidence: {facts.get('confidence') or 'not stated'}.\n\n"
            "**Practical example:** A high demand index with few mapped competitors may indicate an underserved segment, but confirm whether those customers already travel elsewhere to buy.\n\n"
            "**Recommended action:** Open Market Intelligence for the full breakdown, then verify the top gaps with local customers and suppliers.\n\n"
            "**Important risks:** Population and demand are estimates. Do not treat them as guaranteed sales."
        )

    recs = _recommendation_lines(context, "en")
    top = (f" Top local options from your latest analysis: {recs[0]}" + (f"; {recs[1]}" if len(recs) > 1 else "")) if recs else ""
    if calc:
        return (
            f"**Direct answer:** I can answer your question using your saved context for {place}.\n\n"
            f"**Relevant analysis:** Available margin capital {_fmt(calc['available_margin'])}; estimated project cost {_fmt(calc['project_cost'])} (10% contribution); eligible scheme {calc['scheme'] or 'none within supported limits'}; eligible loan {_fmt(calc['eligible_loan'])}."
            + (f" Market: {facts['competitor_count']} mapped competitor(s), demand index {facts['demand']:.1f}/100." if facts.get('competitor_count') is not None and isinstance(facts.get('demand'), (int, float)) else "")
            + top
            + "\n\n**Practical example:** Ask “How many competitors are near me?”, “Which scheme fits this amount?”, “What is my quarterly repayment?”, or “Compare the top two business options.”\n\n"
            "**Recommended action:** Ask a specific question. For numbers, I’ll use your saved capital/market data and clearly label estimates.\n\n"
            "**Important risks:** Advisory only, not loan approval. " + _estimate_note(facts)
        )
    return (
        f"**Direct answer:** I can help with GRAM-SETU questions (business ideas, market/competitors, schemes, loan/repayment, risks, and how to use the app) for {place}.\n\n"
        f"**Relevant analysis:** Saved context is incomplete.{(' ' + _estimate_note(facts)) if facts.get('count') is not None or facts.get('demand') is not None else ''}{top}\n\n"
        "**Practical example:** “What business suits ₹1 lakh in my village?”, “How many competitors are near me?”, “Explain Micro Finance vs Term Loan”, “What is my quarterly repayment?”\n\n"
        "**Recommended action:** Add village and margin capital in Profile & Settings, then ask your question. If you want, tell me your business idea and I’ll assess it using your context.\n\n"
        "**Important risks:** I won’t guess missing financial/location data; unverified numbers are labelled as estimates."
    )


def _kn(intent: str, calc: dict | None, location: str | None, context: dict) -> str:
    place = location or "ನಿಮ್ಮ ಸ್ಥಳ"
    facts = _market_facts(context)

    if intent == "loan":
        if not calc:
            return (
                "**ನೇರ ಉತ್ತರ:** ನಿಮ್ಮ ಲಭ್ಯವಿರುವ ಬಂಡವಾಳದ ಮಾಹಿತಿ ಇಲ್ಲ. ಆದ್ದರಿಂದ ನಿಖರ ಯೋಜನಾ ವೆಚ್ಚ ಅಥವಾ ಸಾಲವನ್ನು ಲೆಕ್ಕ ಹಾಕಲು ಸಾಧ್ಯವಿಲ್ಲ.\n\n"
                "**ವಿಶ್ಲೇಷಣೆ:** ಸಾಲ ಅರ್ಹತೆ ನಿಮ್ಮ ಬಂಡವಾಳ, 10% ಫಲಾನುಭವಿ ಕೊಡುಗೆ ಮತ್ತು ಯೋಜನಾ ಮಿತಿಗಳನ್ನು ಅವಲಂಬಿಸಿದೆ. ನಾನು ಊಹಿಸಿ ಹೇಳುವುದಿಲ್ಲ.\n\n"
                "**ಶಿಫಾರಸು ಮಾಡಿದ ಕ್ರಮ:** ಪ್ರೊಫೈಲ್ ಮತ್ತು ಸೆಟ್ಟಿಂಗ್ಸ್‌ನಲ್ಲಿ ಬಂಡವಾಳ ನವೀಕರಿಸಿ, ನಂತರ ಮತ್ತೆ ಕೇಳಿ ಅಥವಾ ಸ್ಮಾರ್ಟ್ ಫೈನಾನ್ಷಿಯಲ್ ಕ್ಯಾಲ್ಕುಲೇಟರ್ ತೆರೆಯಿರಿ.\n\n"
                "**ಮುಖ್ಯ ಅಪಾಯಗಳು:** ಪರಿಶೀಲಿಸದ ಅಂಕಿಅಂಶಗಳ ಆಧಾರದ ಮೇಲೆ ಸಾಲಕ್ಕೆ ಒಪ್ಪಬೇಡಿ. ಯೋಜನೆಯ ನಿಯಮಗಳನ್ನು ಸಂಸ್ಥೆಯೊಂದಿಗೆ ದೃಢೀಕರಿಸಿ."
            )
        line = (
            f"**ನೇರ ಉತ್ತರ:** ನಿಮ್ಮ {_fmt(calc['available_margin'])} ಬಂಡವಾಳದ ಆಧಾರದ ಮೇಲೆ ಅಂದಾಜು ಯೋಜನಾ ವೆಚ್ಚ {_fmt(calc['project_cost'])} (10% ಫಲಾನುಭವಿ ಕೊಡುಗೆ, 90% ಸಾಲ).\n\n"
            f"**ವಿಶ್ಲೇಷಣೆ:** ಯೋಜನೆ: {calc['scheme'] or 'ಬೆಂಬಲಿತ ಮಿತಿಯಲ್ಲಿಲ್ಲ'}. ಅಗತ್ಯ ಸಾಲ: {_fmt(calc['loan_required'])}. ಅರ್ಹ ಸಾಲ (ಮಿತಿ ಸಹಿತ): {_fmt(calc['eligible_loan'])}. ಹೆಚ್ಚುವರಿ ಅಗತ್ಯ: {_fmt(calc['additional_funding_required'])}."
        )
        if calc.get("interest_rate"):
            line += f" ಬಡ್ಡಿ {calc['interest_rate']}%, ಅವಧಿ {calc['tenure_years']} ವರ್ಷ, ಮೊರಟೋರಿಯಂ {calc['moratorium_months']} ತಿಂಗಳು."
            if calc.get("quarterly_instalment"):
                line += f" ಮೊರಟೋರಿಯಂ ನಂತರ ಅಂದಾಜು ತ್ರೈಮಾಸಿಕ ಕಂತು {_fmt(calc['quarterly_instalment'])}."
        line += (
            f"\n\n**ಪ್ರಾಯೋಗಿಕ ಉದಾಹರಣೆ:** {place} ನಲ್ಲಿ {_fmt(calc['project_cost'])} ಯೋಜನೆಗೆ ಫಲಾನುಭವಿ ಸುಮಾರು {_fmt(calc['beneficiary_contribution'])} ಕೊಡಬೇಕು; ಉಳಿದದ್ದನ್ನು ಯೋಜನಾ ಮಿತಿಯೊಳಗೆ ಸಂಸ್ಥೆ ನೀಡುತ್ತದೆ.\n\n"
            "**ಶಿಫಾರಸು ಮಾಡಿದ ಕ್ರಮ:** ಸಾಲ ಮರುಪಾವತಿ ಯೋಜಕದಲ್ಲಿ ಪೂರ್ಣ ತ್ರೈಮಾಸಿಕ ವೇಳಾಪಟ್ಟಿ ಮತ್ತು ಸಾಮರ್ಥ್ಯ ಪರಿಶೀಲಿಸಿ.\n\n"
            "**ಮುಖ್ಯ ಅಪಾಯಗಳು:** ಇದು ಯೋಜನಾ ಅಂದಾಜು ಮಾತ್ರ, ಸಾಲ ಅನುಮೋದನೆ ಅಲ್ಲ. ಮೊರಟೋರಿಯಂ ಬಡ್ಡಿ ರದ್ದಾಗುವುದಿಲ್ಲ."
        )
        if calc.get("warnings"):
            line += "\n\nಎಚ್ಚರಿಕೆ: " + " ".join(calc["warnings"])
        return line

    if intent == "about":
        return (
            "**ನೇರ ಉತ್ತರ:** GRAM-SETU AI ಗ್ರಾಮೀಣ ಉದ್ಯಮ ಯೋಜನಾ ವೇದಿಕೆ (ಸಲಹೆ ಮಾತ್ರ; ಬ್ಯಾಂಕ್ ಅಥವಾ ಅಧಿಕೃತ ಸಾಲ ಅನುಮೋದನೆ ಅಲ್ಲ).\n\n"
            "**ವಿಶ್ಲೇಷಣೆ:**\n"
            "• ಮಾರುಕಟ್ಟೆ ಬುದ್ಧಿಮತ್ತೆ — 5–10 ಕಿಮೀ ವ್ಯಾಪ್ತಿಯಲ್ಲಿ ಜನಸಂಖ್ಯೆ/ಬೇಡಿಕೆ ಅಂದಾಜು, ನಕ್ಷೆಯ ಸ್ಪರ್ಧಿಗಳು, ಮಾಹಿತಿ ಮೂಲ/ವಿಶ್ವಾಸ ಲೇಬಲ್.\n"
            "• ವ್ಯಾಪಾರ ಅವಕಾಶ ಶಿಫಾರಸುಗಳು — ಅಂಕ, ಹೂಡಿಕೆ, ಬೇಡಿಕೆ, ಸ್ಪರ್ಧೆ ಮತ್ತು ಅಂದಾಜು ಮಾಸಿಕ ಲಾಭದ ಆಧಾರದ ಮೇಲೆ ಶ್ರೇಣಿ.\n"
            "• ಸ್ಮಾರ್ಟ್ ಹಣಕಾಸು ಕ್ಯಾಲ್ಕುಲೇಟರ್ — 10% ಕೊಡುಗೆಯಿಂದ ಯೋಜನಾ ವೆಚ್ಚ, ಅರ್ಹ ಯೋಜನೆ/ಸಾಲ ಮತ್ತು ಎಚ್ಚರಿಕೆಗಳು.\n"
            "• ಸಾಲ ಮರುಪಾವತಿ ಯೋಜಕ — ಮೊರಟೋರಿಯಂ ಸಹಿತ ತ್ರೈಮಾಸಿಕ ವೇಳಾಪಟ್ಟಿ.\n"
            "• AI ಸಲಹೆಗಾರ — ನಿಮ್ಮ ಪ್ರೊಫೈಲ್/ಮಾರುಕಟ್ಟೆ/ಸಾಲ ಸಂದರ್ಭ ಬಳಸಿ EN/KN/HI ನಲ್ಲಿ ಉತ್ತರ.\n\n"
            "**ಶಿಫಾರಸು ಮಾಡಿದ ಕ್ರಮ:** ಪ್ರೊಫೈಲ್‌ನಲ್ಲಿ ಊರು ಮತ್ತು ಬಂಡವಾಳ ನಮೂದಿಸಿ, 'ನನ್ನ ಊರನ್ನು ವಿಶ್ಲೇಷಿಸಿ' ನಡೆಸಿ, ನಂತರ ಯಾವುದೇ ಪ್ರಶ್ನೆ ಕೇಳಿ (ಮಾರುಕಟ್ಟೆ, ಸ್ಪರ್ಧೆ, ಯೋಜನೆ, ಕಂತು, ಅಪಾಯ).\n\n"
            "**ಮುಖ್ಯ ಅಪಾಯಗಳು:** ಮಾರುಕಟ್ಟೆ ಅಂಕಿಅಂಶಗಳು ಅಂದಾಜು/ಪ್ರದರ್ಶನವಾಗಿರಬಹುದು. ಸಾಲ ಫಲಿತಾಂಶಗಳು ಯೋಜನಾ ಅಂದಾಜು, ಅಧಿಕೃತ ಅನುಮೋದನೆ ಅಲ್ಲ."
        )

    if intent == "scheme":
        return (
            "**ನೇರ ಉತ್ತರ:** ಯೋಜನಾ ವೆಚ್ಚದ ಆಧಾರದ ಮೇಲೆ GRAM-SETU AI ಎರಡು ಯೋಜನೆಗಳಲ್ಲಿ ಒಂದನ್ನು ಸೂಚಿಸುತ್ತದೆ.\n\n"
            "**ವಿಶ್ಲೇಷಣೆ:**\n"
            "• ಮೈಕ್ರೋ ಫೈನಾನ್ಸ್ — ಯೋಜನಾ ವೆಚ್ಚ ₹1,40,000 ವರೆಗೆ, ಸಾಲ ₹1,25,000 ವರೆಗೆ, 6.5% ಬಡ್ಡಿ, 3 ವರ್ಷ, 3 ತಿಂಗಳ ಮೊರಟೋರಿಯಂ.\n"
            "• ಟರ್ಮ್ ಲೋನ್ — ವೆಚ್ಚ ₹1,40,000 ಮೇಲೆ ₹50,00,000 ವರೆಗೆ, ಸಾಲ ₹45,00,000 ವರೆಗೆ, 8% ಬಡ್ಡಿ, 7 ವರ್ಷ, 6 ತಿಂಗಳ ಮೊರಟೋರಿಯಂ.\n\n"
            "**ಶಿಫಾರಸು ಮಾಡಿದ ಕ್ರಮ:** ಸ್ಮಾರ್ಟ್ ಫೈನಾನ್ಷಿಯಲ್ ಕ್ಯಾಲ್ಕುಲೇಟರ್‌ನಲ್ಲಿ ಬಂಡವಾಳ ನಮೂದಿಸಿ ನಿಮ್ಮ ನಿಖರ ಯೋಜನೆ ಮತ್ತು ಅರ್ಹ ಮೊತ್ತ ನೋಡಿ.\n\n"
            "**ಮುಖ್ಯ ಅಪಾಯಗಳು:** ಯೋಜನಾ ಮಿತಿ ಮತ್ತು ಬಡ್ಡಿ ದರ ಬದಲಾಗಬಹುದು; ಬ್ಯಾಂಕ್‌ನಲ್ಲಿ ಪ್ರಸ್ತುತ ನಿಯಮಗಳನ್ನು ದೃಢೀಕರಿಸಿ."
        )

    if intent == "competition":
        if facts["count"] is None:
            return (
                "**ನೇರ ಉತ್ತರ:** ನಿಮ್ಮ ಸ್ಥಳದ ಸ್ಪರ್ಧಿಗಳ ಪರಿಶೀಲಿತ ಸಂಖ್ಯೆ ನನ್ನಲ್ಲಿ ಇಲ್ಲ; ನಾನು ಊಹಿಸಿ ಹೇಳುವುದಿಲ್ಲ.\n\n"
                "**ವಿಶ್ಲೇಷಣೆ:** 5–10 ಕಿಮೀ ವ್ಯಾಪ್ತಿಯಲ್ಲಿ ಎಷ್ಟು ಅಂಗಡಿಗಳಿವೆ ಮತ್ತು ಗ್ರಾಹಕರು ಎಷ್ಟು ಸುಲಭವಾಗಿ ತಲುಪುತ್ತಾರೆ ಎಂಬುದರ ಮೇಲೆ ಸ್ಪರ್ಧೆ ನಿರ್ಧಾರವಾಗುತ್ತದೆ.\n\n"
                "**ಶಿಫಾರಸು ಮಾಡಿದ ಕ್ರಮ:** ಮಾರುಕಟ್ಟೆ ವಿಶ್ಲೇಷಣೆ ನಡೆಸಿ, ನಂತರ ಸ್ಪರ್ಧಿ ನಕ್ಷೆ ತೆರೆಯಿರಿ. ಸ್ಥಳೀಯ ಭೇಟಿಯಲ್ಲಿ ಅಂಗಡಿಗಳನ್ನು ಎಣಿಸಿ ವರ್ಗೀಕರಿಸಿ.\n\n"
                "**ಮುಖ್ಯ ಅಪಾಯಗಳು:** ಸ್ಪರ್ಧೆಯನ್ನು ಕಡಿಮೆ ಅಂದಾಜು ಮಾಡಿದರೆ ಅಧಿಕ ಹೂಡಿಕೆ ಮತ್ತು ಬೆಲೆ ಸ್ಪರ್ಧೆ; ಹೆಚ್ಚು ಅಂದಾಜು ಮಾಡಿದರೆ ಒಳ್ಳೆಯ ಅವಕಾಶ ತಪ್ಪಬಹುದು."
            )
        extra = []
        if isinstance(facts["demand"], (int, float)):
            extra.append(f"ಬೇಡಿಕೆ ಸೂಚ್ಯಂಕ {facts['demand']:.1f}/100 (ಅಂದಾಜು).")
        if isinstance(facts["population"], (int, float)):
            extra.append(f"ಜನಸಂಖ್ಯೆ ಅಂದಾಜು {facts['population']:,.0f}.")
        return (
            f"**ನೇರ ಉತ್ತರ:** ನಿಮ್ಮ ಇತ್ತೀಚಿನ ವಿಶ್ಲೇಷಣೆಯಲ್ಲಿ {place} ಸುತ್ತ {facts['count']} ಸ್ಪರ್ಧಿ/ಅಂಗಡಿ ದಾಖಲಾಗಿವೆ.\n\n"
            "**ವಿಶ್ಲೇಷಣೆ:** " + " ".join(extra) + " " + _estimate_note(facts, "kn") + "\n\n"
            "**ಪ್ರಾಯೋಗಿಕ ಉದಾಹರಣೆ:** ಅದೇ ವಸ್ತು ಮಾರುವ ಅಂಗಡಿಗಳಿದ್ದರೂ ಮನೆ ಬೀದಿ ವಿತರಣೆ, ರಿಪೇರಿ ಅಥವಾ ದೀರ್ಘ ಸಮಯ ತೆರೆದಿರುವ ಸೇವೆ ಯಾರೂ ನೀಡದಿದ್ದರೆ ಅದು ನಿಮ್ಮ ವ್ಯತ್ಯಾಸವಾಗಬಹುದು.\n\n"
            "**ಶಿಫಾರಸು ಮಾಡಿದ ಕ್ರಮ:** ಹತ್ತಿರದ ಅಂಗಡಿಗಳಿಗೆ ಭೇಟಿ ನೀಡಿ ಬೆಲೆ, ವಸ್ತು ಮತ್ತು ಗ್ರಾಹಕರ ಸಮಯ ಗಮನಿಸಿ; ಒಂದು ಕಡಿಮೆ ಸೇವೆ ಪಡೆಯುತ್ತಿರುವ ಗುಂಪನ್ನು ಆಯ್ಕೆ ಮಾಡಿ.\n\n"
            "**ಮುಖ್ಯ ಅಪಾಯಗಳು:** ಕಡಿಮೆ ಸ್ಪರ್ಧಿ ಸಂಖ್ಯೆ ಕಡಿಮೆ ಬೇಡಿಕೆಯನ್ನೂ ಸೂಚಿಸಬಹುದು. ಹೊಸ ಪ್ರವೇಶಕರು ನಿಮ್ಮ ಮಾದರಿಯನ್ನು ನಕಲಿಸಿ ಲಾಭಾಂಶ ಕಡಿಮೆ ಮಾಡಬಹುದು."
        )

    if intent == "business":
        recs = _recommendation_lines(context, "kn")
        if recs:
            return (
                "**ನೇರ ಉತ್ತರ:** ನಿಮ್ಮ ಇತ್ತೀಚಿನ ಸ್ಥಳೀಯ ವಿಶ್ಲೇಷಣೆಯ ಪ್ರಕಾರ ಪ್ರಮುಖ ಆಯ್ಕೆಗಳು:\n"
                + "\n".join(f"{i + 1}. {line}" for i, line in enumerate(recs))
                + "\n\n**ವಿಶ್ಲೇಷಣೆ:** ಈ ಅಂಕಗಳು ಸ್ಥಳೀಯ ಬೇಡಿಕೆ, ಸ್ಪರ್ಧೆ ಮತ್ತು ಬಂಡವಾಳ ಹೊಂದಾಣಿಕೆಯನ್ನು ಸೇರಿಸುತ್ತವೆ. " + _estimate_note(facts, "kn")
                + "\n\n**ಶಿಫಾರಸು ಮಾಡಿದ ಕ್ರಮ:** ಅವಕಾಶಗಳ ಪಟ್ಟಿಯಲ್ಲಿ ವಿವರ ಹೋಲಿಸಿ, ನಂತರ ಸ್ಥಳೀಯ ಭೇಟಿ ಮತ್ತು 10–15 ಗ್ರಾಹಕರ ಸಂಭಾಷಣೆಯಿಂದ ಬೇಡಿಕೆ ಪರಿಶೀಲಿಸಿ.\n\n"
                "**ಮುಖ್ಯ ಅಪಾಯಗಳು:** ಬೇಡಿಕೆ ಮತ್ತು ಸ್ಪರ್ಧೆ ಅಂದಾಜು. 2–3 ತಿಂಗಳ ಕೆಲಸದ ಬಂಡವಾಳ ಇಟ್ಟುಕೊಳ್ಳಿ."
            )
        if calc:
            return (
                f"**ನೇರ ಉತ್ತರ:** {place} ನಲ್ಲಿ {_fmt(calc['available_margin'])} ಬಂಡವಾಳದೊಂದಿಗೆ ಅಂದಾಜು ಯೋಜನಾ ವೆಚ್ಚ {_fmt(calc['project_cost'])}.\n\n"
                "**ವಿಶ್ಲೇಷಣೆ:** ನಿಮ್ಮ ಬಂಡವಾಳ ಈ ಗಾತ್ರಕ್ಕೆ ಸರಿಹೊಂದುತ್ತದೆ, ಆದರೆ ಯಾವ ವ್ಯಾಪಾರ ಉತ್ತಮ ಎಂಬುದು ಸ್ಥಳೀಯ ಬೇಡಿಕೆ, ಸ್ಪರ್ಧೆ ಮತ್ತು ಅನುಭವವನ್ನು ಅವಲಂಬಿಸಿದೆ.\n\n"
                "**ಶಿಫಾರಸು ಮಾಡಿದ ಕ್ರಮ:** 'ನನ್ನ ಊರನ್ನು ವಿಶ್ಲೇಷಿಸಿ' ಚಲಾಯಿಸಿ — ಬೇಡಿಕೆ, ಸ್ಪರ್ಧೆ ಮತ್ತು ಬ್ರೇಕ್-ಈವನ್ ಸಹಿತ ಶಿಫಾರಸುಗಳು ಸಿಗುತ್ತವೆ.\n\n"
                "**ಮುಖ್ಯ ಅಪಾಯಗಳು:** ಬಂಡವಾಳದ ಆಧಾರದಲ್ಲಿ ಮಾತ್ರ ವ್ಯಾಪಾರ ಆಯ್ಕೆ ಮಾಡಬೇಡಿ; ಗ್ರಾಹಕರ ಹರಿವು ಮತ್ತು ಸ್ಥಳೀಯ ಸ್ಪರ್ಧೆ ಪರಿಶೀಲಿಸಿ."
            )
        return (
            "**ನೇರ ಉತ್ತರ:** ನಿಮ್ಮ ಲಭ್ಯವಿರುವ ಬಂಡವಾಳ ಮತ್ತು ಸ್ಥಳದ ಮಾಹಿತಿ ಇಲ್ಲ, ಆದ್ದರಿಂದ ನಿಖರ ಸಲಹೆ ನೀಡಲು ಸಾಧ್ಯವಿಲ್ಲ.\n\n"
            "**ಶಿಫಾರಸು ಮಾಡಿದ ಕ್ರಮ:** ಪ್ರೊಫೈಲ್‌ನಲ್ಲಿ ಊರು ಮತ್ತು ಬಂಡವಾಳ ನವೀಕರಿಸಿ, ನಂತರ ಮಾರುಕಟ್ಟೆ ವಿಶ್ಲೇಷಣೆ ನಡೆಸಿ.\n\n"
            "**ಮುಖ್ಯ ಅಪಾಯಗಳು:** ಸ್ಥಳೀಯ ಮಾಹಿತಿ ಇಲ್ಲದೆ ನೀಡುವ ಸಲಹೆ ತಪ್ಪು ವ್ಯಾಪಾರ ಅಥವಾ ಭಾರವಾದ ಸಾಲಕ್ಕೆ ಕಾರಣವಾಗಬಹುದು."
        )

    if intent == "risk":
        return (
            "**ನೇರ ಉತ್ತರ:** ಗ್ರಾಮೀಣ ವ್ಯಾಪಾರದ ಮುಖ್ಯ ಅಪಾಯಗಳು — ಬೇಡಿಕೆಯ ಋತುಮಾನ, ಕೆಲಸದ ಬಂಡವಾಳ ಕೊರತೆ, ಇನ್‌ಪುಟ್ ಬೆಲೆ ಏರಿಳಿತ, ಪೂರೈಕೆ ತೊಂದರೆ ಮತ್ತು ಸ್ಥಳೀಯ ಸ್ಪರ್ಧೆ.\n\n"
            "**ವಿಶ್ಲೇಷಣೆ:** ಸಾಲದ ಮೇಲೆ ಹೆಚ್ಚು ಅವಲಂಬನೆ ಇದ್ದಾಗ ಮತ್ತು ಮೊರಟೋರಿಯಂ ಮುಗಿದ ತಕ್ಷಣ ಕಂತು ಬಂದಾಗ ಈ ಅಪಾಯಗಳು ಹೆಚ್ಚು.\n\n"
            "**ಪ್ರಾಯೋಗಿಕ ಉದಾಹರಣೆ:** 2–3 ತಿಂಗಳ ನಿರ್ವಹಣಾ ವೆಚ್ಚವನ್ನು ಪ್ರತ್ಯೇಕವಾಗಿ ಇಟ್ಟುಕೊಳ್ಳಿ.\n\n"
            "**ಶಿಫಾರಸು ಮಾಡಿದ ಕ್ರಮ:** ಸರಳ ನಗದು ಹರಿವು ಯೋಜನೆ ಮಾಡಿ, ಸಹಕಾರ ಸಂಘಗಳನ್ನು ಸೇರಿ, ಹೂಡಿಕೆಗೆ ಮೊದಲು ಬೇಡಿಕೆ ಪರಿಶೀಲಿಸಿ.\n\n"
            "**ಮುಖ್ಯ ಅಪಾಯಗಳು:** ಲಾಭದಾಯಕ ವ್ಯಾಪಾರವೂ ನಗದು ಹರಿವಿನ ಸಮಯ ತಪ್ಪಿನಿಂದ ವಿಫಲವಾಗಬಹುದು."
        )

    if intent == "market":
        if facts["count"] is None and facts["demand"] is None:
            return (
                "**ನೇರ ಉತ್ತರ:** ನಿಮ್ಮ ಸ್ಥಳದ ಮಾರುಕಟ್ಟೆ ವಿಶ್ಲೇಷಣೆ ಇನ್ನೂ ಇಲ್ಲ; ಬೇಡಿಕೆ, ಜನಸಂಖ್ಯೆ ಅಥವಾ ಸ್ಪರ್ಧಿ ಸಂಖ್ಯೆ ಹೇಳಲು ಸಾಧ್ಯವಿಲ್ಲ.\n\n"
                "**ಶಿಫಾರಸು ಮಾಡಿದ ಕ್ರಮ:** ಹೈಪರ್‌ಲೋಕಲ್ ಮಾರುಕಟ್ಟೆ ಬುದ್ಧಿಮತ್ತೆ ತೆರೆದು ನಿಮ್ಮ ಊರನ್ನು ವಿಶ್ಲೇಷಿಸಿ.\n\n"
                "**ಮುಖ್ಯ ಅಪಾಯಗಳು:** ಸಾಮಾನ್ಯ ಮಾರುಕಟ್ಟೆ ಸಲಹೆ ಸ್ಥಳೀಯ ಪರಿಸ್ಥಿತಿಗೆ ಹೊಂದಿಕೆಯಾಗದಿರಬಹುದು."
            )
        bits = []
        if isinstance(facts["demand"], (int, float)):
            bits.append(f"ಬೇಡಿಕೆ ಸೂಚ್ಯಂಕ {facts['demand']:.1f}/100")
        if isinstance(facts["population"], (int, float)):
            bits.append(f"ಜನಸಂಖ್ಯೆ ಅಂದಾಜು {facts['population']:,.0f}")
        if facts["count"] is not None:
            bits.append(f"{facts['count']} ಸ್ಪರ್ಧಿ ದಾಖಲೆ")
        return (
            "**ನೇರ ಉತ್ತರ:** ನಿಮ್ಮ ಇತ್ತೀಚಿನ ವಿಶ್ಲೇಷಣೆ: " + ", ".join(bits) + ".\n\n"
            f"**ವಿಶ್ಲೇಷಣೆ:** {_estimate_note(facts, "kn")}\n\n"
            "**ಶಿಫಾರಸು ಮಾಡಿದ ಕ್ರಮ:** ಮಾರುಕಟ್ಟೆ ಬುದ್ಧಿಮತ್ತೆಯಲ್ಲಿ ಪೂರ್ಣ ವಿವರ ನೋಡಿ, ನಂತರ ಸ್ಥಳೀಯ ಗ್ರಾಹಕರು ಮತ್ತು ಪೂರೈಕೆದಾರರೊಂದಿಗೆ ಪರಿಶೀಲಿಸಿ.\n\n"
            "**ಮುಖ್ಯ ಅಪಾಯಗಳು:** ಜನಸಂಖ್ಯೆ ಮತ್ತು ಬೇಡಿಕೆ ಅಂದಾಜು; ಖಾತರಿಯ ಮಾರಾಟವಲ್ಲ."
        )

    recs = _recommendation_lines(context, "kn")
    top = (f" ನಿಮ್ಮ ಇತ್ತೀಚಿನ ವಿಶ್ಲೇಷಣೆಯ ಪ್ರಮುಖ ಆಯ್ಕೆ: {recs[0]}." if recs else "")
    if calc:
        return (
            f"**ನೇರ ಉತ್ತರ:** {place}ಗಾಗಿ ನಿಮ್ಮ ಉಳಿಸಿದ ಮಾಹಿತಿಯ ಆಧಾರದ ಮೇಲೆ ನಾನು ಉತ್ತರಿಸಬಹುದು.\n\n"
            f"**ವಿಶ್ಲೇಷಣೆ:** ಲಭ್ಯ ಬಂಡವಾಳ {_fmt(calc['available_margin'])}; ಅಂದಾಜು ಯೋಜನಾ ವೆಚ್ಚ {_fmt(calc['project_cost'])}; ಅರ್ಹ ಯೋಜನೆ {calc['scheme'] or 'ಬೆಂಬಲಿತ ಮಿತಿಯಲ್ಲಿಲ್ಲ'}; ಅರ್ಹ ಸಾಲ {_fmt(calc['eligible_loan'])}."
            + (f" ಮಾರುಕಟ್ಟೆ: {facts['competitor_count']} ಸ್ಪರ್ಧಿಗಳು, ಬೇಡಿಕೆ ಸೂಚ್ಯಂಕ {facts['demand']:.1f}/100." if facts.get('competitor_count') is not None and isinstance(facts.get('demand'), (int, float)) else "")
            + top
            + "\n\n**ಪ್ರಾಯೋಗಿಕ ಉದಾಹರಣೆ:** “ನನ್ನ ಹತ್ತಿರ ಎಷ್ಟು ಸ್ಪರ್ಧಿಗಳಿದ್ದಾರೆ?”, “ಈ ಮೊತ್ತಕ್ಕೆ ಯಾವ ಯೋಜನೆ?”, “ನನ್ನ ತ್ರೈಮಾಸಿಕ ಕಂತು ಎಷ್ಟು?” ಎಂದು ಕೇಳಿ.\n\n"
            "**ಶಿಫಾರಸು ಮಾಡಿದ ಕ್ರಮ:** ನಿರ್ದಿಷ್ಟ ಪ್ರಶ್ನೆ ಕೇಳಿ; ನಾನು ನಿಮ್ಮ ಉಳಿಸಿದ ಮಾಹಿತಿ ಬಳಸಿ ಅಂದಾಜುಗಳನ್ನು ಸ್ಪಷ್ಟವಾಗಿ ಗುರುತಿಸುತ್ತೇನೆ.\n\n"
            "**ಮುಖ್ಯ ಅಪಾಯಗಳು:** ಇದು ಸಲಹೆ ಮಾತ್ರ, ಸಾಲ ಅನುಮೋದನೆ ಅಲ್ಲ. " + _estimate_note(facts, "kn")
        )
    return (
        f"**ನೇರ ಉತ್ತರ:** {place}ಗಾಗಿ GRAM-SETU ವಿಷಯಗಳಲ್ಲಿ (ವ್ಯಾಪಾರ, ಮಾರುಕಟ್ಟೆ/ಸ್ಪರ್ಧೆ, ಯೋಜನೆ, ಸಾಲ/ಕಂತು, ಅಪಾಯ, ಅಪ್ಲಿಕೇಶನ್ ಬಳಕೆ) ನಾನು ಸಹಾಯ ಮಾಡಬಹುದು.\n\n"
        f"**ವಿಶ್ಲೇಷಣೆ:** ಉಳಿಸಿದ ಮಾಹಿತಿ ಅಪೂರ್ಣವಾಗಿದೆ.{top}\n\n"
        "**ಶಿಫಾರಸು ಮಾಡಿದ ಕ್ರಮ:** ಪ್ರೊಫೈಲ್‌ನಲ್ಲಿ ಊರು ಮತ್ತು ಬಂಡವಾಳ ನವೀಕರಿಸಿ, ನಂತರ ನಿಮ್ಮ ಪ್ರಶ್ನೆ ಕೇಳಿ.\n\n"
        "**ಮುಖ್ಯ ಅಪಾಯಗಳು:** ಕಾಣೆಯಾದ ಆರ್ಥಿಕ/ಸ್ಥಳ ಮಾಹಿತಿಯನ್ನು ನಾನು ಊಹಿಸುವುದಿಲ್ಲ."
    )


def _hi(intent: str, calc: dict | None, location: str | None, context: dict) -> str:
    place = location or "आपका स्थान"
    facts = _market_facts(context)

    if intent == "loan":
        if not calc:
            return (
                "**सीधा उत्तर:** आपकी उपलब्ध पूंजी की जानकारी नहीं है, इसलिए सटीक परियोजना लागत या ऋण की गणना नहीं कर सकता।\n\n"
                "**विश्लेषण:** ऋण पात्रता आपकी पूंजी, 10% लाभार्थी योगदान और योजना सीमाओं पर निर्भर है। मैं अनुमान नहीं लगाऊंगा।\n\n"
                "**अनुशंसित कदम:** प्रोफ़ाइल और सेटिंग्स में पूंजी अपडेट करें, फिर दोबारा पूछें या स्मार्ट वित्तीय कैलकुलेटर खोलें।\n\n"
                "**महत्वपूर्ण जोखिम:** बिना सत्यापित आंकड़ों के आधार पर ऋण न लें; योजना की शर्तें संस्थान से पुष्टि करें।"
            )
        line = (
            f"**सीधा उत्तर:** आपकी {_fmt(calc['available_margin'])} पूंजी के आधार पर अनुमानित परियोजना लागत {_fmt(calc['project_cost'])} है (10% लाभार्थी योगदान, 90% संस्थागत ऋण)।\n\n"
            f"**विश्लेषण:** योजना: {calc['scheme'] or 'समर्थित सीमा में नहीं'}. आवश्यक ऋण: {_fmt(calc['loan_required'])}. पात्र ऋण (सीमा सहित): {_fmt(calc['eligible_loan'])}. अतिरिक्त आवश्यकता: {_fmt(calc['additional_funding_required'])}."
        )
        if calc.get("interest_rate"):
            line += f" ब्याज {calc['interest_rate']}%, अवधि {calc['tenure_years']} वर्ष, मोराटोरियम {calc['moratorium_months']} माह."
            if calc.get("quarterly_instalment"):
                line += f" मोराटोरियम के बाद अनुमानित त्रैमासिक किस्त {_fmt(calc['quarterly_instalment'])}."
        line += (
            f"\n\n**व्यावहारिक उदाहरण:** {place} में {_fmt(calc['project_cost'])} की योजना में लाभार्थी लगभग {_fmt(calc['beneficiary_contribution'])} देगा; शेष राशि योजना सीमा के भीतर संस्थान देगा।\n\n"
            "**अनुशंसित कदम:** ऋण पुनर्भुगतान योजनाकार में पूरा त्रैमासिक शेड्यूल और वहनीयता देखें।\n\n"
            "**महत्वपूर्ण जोखिम:** यह केवल योजना अनुमान है, ऋण स्वीकृति नहीं। मोराटोरियम ब्याज माफ नहीं होता।"
        )
        if calc.get("warnings"):
            line += "\n\nचेतावनी: " + " ".join(calc["warnings"])
        return line

    if intent == "about":
        return (
            "**सीधा उत्तर:** GRAM-SETU AI ग्रामीण उद्यम योजना मंच है (केवल सलाह; बैंक या आधिकारिक ऋण स्वीकृति नहीं)।\n\n"
            "**विश्लेषण:**\n"
            "• बाज़ार इंटेलिजेंस — 5–10 किमी में जनसंख्या/मांग अनुमान, मैप किए प्रतिस्पर्धी, डेटा स्रोत/विश्वास लेबल।\n"
            "• व्यवसाय अवसर सुझाव — स्कोर, निवेश, मांग, प्रतिस्पर्धा और अनुमानित मासिक लाभ के आधार पर रैंकिंग।\n"
            "• स्मार्ट वित्तीय कैलकुलेटर — 10% योगदान से परियोजना लागत, पात्र योजना/ऋण और चेतावनियाँ।\n"
            "• ऋण पुनर्भुगतान योजनाकार — मोराटोरियम सहित त्रैमासिक शेड्यूल।\n"
            "• AI सलाहकार — आपकी प्रोफ़ाइल/बाज़ार/ऋण संदर्भ के साथ EN/KN/HI में उत्तर।\n\n"
            "**अनुशंसित कदम:** प्रोफ़ाइल में गाँव और पूंजी भरें, 'मेरे गाँव का विश्लेषण करें' चलाएँ, फिर कोई भी प्रश्न पूछें (बाज़ार, प्रतिस्पर्धा, योजना, किस्त, जोखिम)।\n\n"
            "**महत्वपूर्ण जोखिम:** बाज़ार आंकड़े अनुमान/डेमो हो सकते हैं। ऋण परिणाम योजना अनुमान हैं, आधिकारिक स्वीकृति नहीं।"
        )

    if intent == "scheme":
        return (
            "**सीधा उत्तर:** परियोजना लागत के आधार पर GRAM-SETU AI दो योजनाओं में से एक सुझाता है।\n\n"
            "**विश्लेषण:**\n"
            "• माइक्रो फाइनेंस — परियोजना लागत ₹1,40,000 तक, ऋण ₹1,25,000 तक, 6.5% ब्याज, 3 वर्ष, 3 माह मोराटोरियम।\n"
            "• टर्म लोन — लागत ₹1,40,000 से अधिक ₹50,00,000 तक, ऋण ₹45,00,000 तक, 8% ब्याज, 7 वर्ष, 6 माह मोराटोरियम।\n\n"
            "**अनुशंसित कदम:** स्मार्ट वित्तीय कैलकुलेटर में पूंजी डालकर अपनी सटीक योजना और पात्र राशि देखें।\n\n"
            "**महत्वपूर्ण जोखिम:** योजना सीमा और ब्याज दर बदल सकती है; बैंक से वर्तमान शर्तें पुष्टि करें।"
        )

    if intent == "competition":
        if facts["count"] is None:
            return (
                "**सीधा उत्तर:** आपके स्थान के प्रतिस्पर्धियों की सत्यापित संख्या मेरे पास नहीं है; मैं अनुमान नहीं लगाऊंगा।\n\n"
                "**विश्लेषण:** प्रतिस्पर्धा इस पर निर्भर है कि 5–10 किमी क्षेत्र में कितनी मिलती-जुलती दुकानें हैं और ग्राहक उन तक कितनी आसानी से पहुँचते हैं।\n\n"
                "**अनुशंसित कदम:** बाज़ार विश्लेषण चलाएं, फिर प्रतिस्पर्धी मैपिंग खोलें। स्थानीय दौरे में दुकानें गिनें और वर्गीकृत करें।\n\n"
                "**महत्वपूर्ण जोखिम:** प्रतिस्पर्धा कम आँकने से अधिक निवेश और कीमत युद्ध; अधिक आँकने से अच्छा अवसर छूट सकता है।"
            )
        extra = []
        if isinstance(facts["demand"], (int, float)):
            extra.append(f"मांग सूचकांक {facts['demand']:.1f}/100 (अनुमान)।")
        if isinstance(facts["population"], (int, float)):
            extra.append(f"जनसंख्या अनुमान {facts['population']:,.0f}.")
        return (
            f"**सीधा उत्तर:** आपके नवीनतम विश्लेषण में {place} के आसपास {facts['count']} प्रतिस्पर्धी/दुकानें दर्ज हैं।\n\n"
            "**विश्लेषण:** " + " ".join(extra) + " " + _estimate_note(facts, "hi") + "\n\n"
            "**व्यावहारिक उदाहरण:** अगर वही सामान बेचने वाली दुकानें हैं लेकिन कोई होम डिलीवरी, मरम्मत या लंबे समय तक सेवा नहीं देती, तो वही आपका अंतर बन सकता है।\n\n"
            "**अनुशंसित कदम:** आसपास की दुकानों पर जाएं, कीमत, सामान और व्यस्त समय देखें; केवल कीमत पर लड़ने के बजाय एक कम सेवा वाले वर्ग को चुनें।\n\n"
            "**महत्वपूर्ण जोखिम:** कम प्रतिस्पर्धी संख्या कम मांग भी दर्शा सकती है। नए प्रवेशक आपका मॉडल कॉपी कर मार्जिन घटा सकते हैं।"
        )

    if intent == "business":
        recs = _recommendation_lines(context, "hi")
        if recs:
            return (
                "**सीधा उत्तर:** आपके नवीनतम स्थानीय विश्लेषण के अनुसार प्रमुख विकल्प:\n"
                + "\n".join(f"{i + 1}. {line}" for i, line in enumerate(recs))
                + "\n\n**विश्लेषण:** ये स्कोर स्थानीय मांग, प्रतिस्पर्धा और पूंजी-अनुकूलता को जोड़ते हैं। " + _estimate_note(facts, "hi")
                + "\n\n**अनुशंसित कदम:** अवसर सूची में विवरण की तुलना करें, फिर स्थानीय दौरे और 10–15 ग्राहकों से बातचीत से मांग सत्यापित करें।\n\n"
                "**महत्वपूर्ण जोखिम:** मांग और प्रतिस्पर्धा अनुमान हैं। 2–3 माह की कार्यशील पूंजी रखें।"
            )
        if calc:
            return (
                f"**सीधा उत्तर:** {place} में {_fmt(calc['available_margin'])} पूंजी के साथ अनुमानित परियोजना लागत {_fmt(calc['project_cost'])} है।\n\n"
                "**विश्लेषण:** आपकी पूंजी इस आकार के लिए उपयुक्त है, लेकिन कौन सा व्यवसाय सर्वोत्तम है यह स्थानीय मांग, प्रतिस्पर्धा और अनुभव पर निर्भर है।\n\n"
                "**अनुशंसित कदम:** 'मेरे गाँव का विश्लेषण करें' चलाएँ — मांग, प्रतिस्पर्धा और ब्रेक-ईवन सहित सुझाव मिलेंगे।\n\n"
                "**महत्वपूर्ण जोखिम:** केवल पूंजी के आधार पर व्यवसाय न चुनें; ग्राहक आवाजाही और स्थानीय प्रतिस्पर्धा जाँचें।"
            )
        return (
            "**सीधा उत्तर:** आपकी उपलब्ध पूंजी और स्थान की जानकारी नहीं है, इसलिए सटीक सलाह नहीं दे सकता।\n\n"
            "**अनुशंसित कदम:** प्रोफ़ाइल में गाँव और पूंजी अपडेट करें, फिर बाज़ार विश्लेषण चलाएं।\n\n"
            "**महत्वपूर्ण जोखिम:** स्थानीय जानकारी के बिना सलाह गलत व्यवसाय या भारी ऋण का कारण बन सकती है।"
        )

    if intent == "risk":
        return (
            "**सीधा उत्तर:** ग्रामीण व्यवसाय के मुख्य जोखिम — मांग की मौसमीता, कार्यशील पूंजी की कमी, इनपुट कीमतों में उतार-चढ़ाव, आपूर्ति बाधा और स्थानीय प्रतिस्पर्धा।\n\n"
            "**विश्लेषण:** जब अधिक पूंजी उधार की हो और मोराटोरियम के तुरंत बाद किस्त शुरू हो, ये जोखिम बढ़ जाते हैं।\n\n"
            "**व्यावहारिक उदाहरण:** 2–3 माह का परिचालन खर्च अलग रखें ताकि एक कमजोर मौसम में किस्त न छूटे।\n\n"
            "**अनुशंसित कदम:** सरल नकदी-प्रवाह योजना बनाएं, स्वयं सहायता समूहों से जुड़ें और निवेश से पहले मांग जाँचें।\n\n"
            "**महत्वपूर्ण जोखिम:** लाभदायक व्यवसाय भी नकदी प्रवाह के समय-अंतर से विफल हो सकता है।"
        )

    if intent == "market":
        if facts["count"] is None and facts["demand"] is None:
            return (
                "**सीधा उत्तर:** आपके स्थान का बाज़ार विश्लेषण अभी नहीं है; मांग, जनसंख्या या प्रतिस्पर्धियों की संख्या नहीं बता सकता।\n\n"
                "**अनुशंसित कदम:** हाइपरलोकल बाज़ार इंटेलिजेंस खोलकर अपने गाँव का विश्लेषण करें।\n\n"
                "**महत्वपूर्ण जोखिम:** सामान्य बाज़ार सलाह स्थानीय स्थिति से मेल नहीं खा सकती।"
            )
        bits = []
        if isinstance(facts["demand"], (int, float)):
            bits.append(f"मांग सूचकांक {facts['demand']:.1f}/100")
        if isinstance(facts["population"], (int, float)):
            bits.append(f"जनसंख्या अनुमान {facts['population']:,.0f}")
        if facts["count"] is not None:
            bits.append(f"{facts['count']} प्रतिस्पर्धी प्रविष्टियाँ")
        return (
            "**सीधा उत्तर:** आपका नवीनतम विश्लेषण: " + ", ".join(bits) + ".\n\n"
            f"**विश्लेषण:** {_estimate_note(facts, "hi")}\n\n"
            "**अनुशंसित कदम:** बाज़ार इंटेलिजेंस में पूरा विवरण देखें, फिर स्थानीय ग्राहकों और आपूर्तिकर्ताओं से पुष्टि करें।\n\n"
            "**महत्वपूर्ण जोखिम:** जनसंख्या और मांग अनुमान हैं; गारंटीकृत बिक्री नहीं।"
        )

    recs = _recommendation_lines(context, "hi")
    top = (f" आपके नवीनतम विश्लेषण का प्रमुख विकल्प: {recs[0]}." if recs else "")
    if calc:
        return (
            f"**सीधा उत्तर:** {place} के लिए आपके सेव किए संदर्भ के आधार पर मैं जवाब दे सकता हूँ।\n\n"
            f"**विश्लेषण:** उपलब्ध पूंजी {_fmt(calc['available_margin'])}; अनुमानित परियोजना लागत {_fmt(calc['project_cost'])}; पात्र योजना {calc['scheme'] or 'समर्थित सीमा में नहीं'}; पात्र ऋण {_fmt(calc['eligible_loan'])}."
            + (f" बाज़ार: {facts['competitor_count']} प्रतिस्पर्धी, मांग सूचकांक {facts['demand']:.1f}/100." if facts.get('competitor_count') is not None and isinstance(facts.get('demand'), (int, float)) else "")
            + top
            + "\n\n**व्यावहारिक उदाहरण:** “मेरे पास कितने प्रतिस्पर्धी हैं?”, “इस राशि के लिए कौन सी योजना?”, “मेरी त्रैमासिक किस्त कितनी है?” पूछें।\n\n"
            "**अनुशंसित कदम:** स्पष्ट प्रश्न पूछें; मैं आपके सेव डेटा का उपयोग करूँगा और अनुमानों को स्पष्ट बताऊँगा।\n\n"
            "**महत्वपूर्ण जोखिम:** यह केवल सलाह है, ऋण स्वीकृति नहीं। " + _estimate_note(facts, "hi")
        )
    return (
        f"**सीधा उत्तर:** {place} के लिए मैं GRAM-SETU से जुड़े सवालों (व्यवसाय, बाज़ार/प्रतिस्पर्धा, योजना, ऋण/किस्त, जोखिम, ऐप उपयोग) में मदद कर सकता हूँ।\n\n"
        f"**विश्लेषण:** सेव किया गया संदर्भ अधूरा है.{top}\n\n"
        "**अनुशंसित कदम:** प्रोफ़ाइल में गाँव और पूंजी अपडेट करें, फिर अपना प्रश्न पूछें।\n\n"
        "**महत्वपूर्ण जोखिम:** मैं गायब वित्तीय/स्थान डेटा का अनुमान नहीं लगाऊँगा।"
    )


def _normalise_messages(history: list[dict] | None, message: str) -> list[dict]:
    cleaned: list[dict] = []
    for turn in history or []:
        role = turn.get("role")
        content = (turn.get("content") or "").strip()
        if role in {"user", "assistant"} and content:
            cleaned.append({"role": role, "content": content[:4000]})
    cleaned.append({"role": "user", "content": message[:6000]})

    compact: list[dict] = []
    for turn in cleaned:
        if compact and compact[-1]["role"] == turn["role"]:
            compact[-1]["content"] = f"{compact[-1]['content']}\n\n{turn['content']}"
        else:
            compact.append(turn)

    compact = compact[-13:]
    while compact and compact[0]["role"] != "user":
        compact.pop(0)
    return compact


def _anthropic_chat(system_prompt: str, messages: list[dict]) -> str | None:
    if not settings.anthropic_enabled:
        return None
    try:
        resp = httpx.post(
            f"{settings.ANTHROPIC_BASE_URL.rstrip('/')}/v1/messages",
            headers={
                "x-api-key": settings.ANTHROPIC_API_KEY,
                "anthropic-version": settings.ANTHROPIC_VERSION,
                "content-type": "application/json",
            },
            json={
                "model": settings.ANTHROPIC_MODEL,
                "max_tokens": settings.ANTHROPIC_MAX_TOKENS,
                "temperature": 0.2,
                "system": system_prompt,
                "messages": messages,
            },
            timeout=settings.ANTHROPIC_TIMEOUT_SECONDS,
        )
        resp.raise_for_status()
        blocks = resp.json().get("content") or []
        text = "".join(
            block.get("text", "")
            for block in blocks
            if block.get("type") == "text"
        ).strip()
        return text or None
    except Exception as exc:  # noqa: BLE001 - degrade to rule engine
        logger.warning("Anthropic advisor request failed: %s", type(exc).__name__)
        return None


def _openai_chat(messages: list[dict], *, base_url: str, model: str, api_key: str = "") -> str | None:
    headers = {"content-type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    try:
        resp = httpx.post(
            f"{base_url.rstrip('/')}/chat/completions",
            headers=headers,
            json={
                "model": model,
                "messages": messages,
                "temperature": 0.2,
                "max_tokens": 1000,
            },
            timeout=90.0,
        )
        resp.raise_for_status()
        payload = resp.json()
        choices = payload.get("choices") or []
        if not choices:
            return None
        content = (choices[0].get("message") or {}).get("content")
        if isinstance(content, str):
            return content.strip() or None
        # Ollama/OpenAI-compatible variants may return a list of parts.
        if isinstance(content, list):
            text = "".join(
                part.get("text", "") for part in content if isinstance(part, dict)
            ).strip()
            return text or None
        return None
    except Exception as exc:  # noqa: BLE001 - degrade to rule engine
        logger.warning("LLM advisor request failed (%s): %s", model, type(exc).__name__)
        return None


def respond(
    message: str,
    language: str,
    context: dict,
    history: list[dict] | None = None,
) -> tuple[str, str]:
    """Return (reply, engine): anthropic, ollama, openai or rule-based."""
    system_prompt = build_system_prompt(language)
    context_summary = (
        "LIVE APPLICATION CONTEXT (trusted user data; use only this and never "
        "invent missing personal, market, bank, payment or scheme details):\n"
        f"{json.dumps(context, ensure_ascii=False, default=str)}"
    )
    llm_messages = _normalise_messages(history, message)

    if settings.anthropic_enabled:
        reply = _anthropic_chat(f"{system_prompt}\n\n{context_summary}", llm_messages)
        if reply:
            return reply, "anthropic"

    if settings.ai_provider in {"ollama", "openai"}:
        base_url = settings.ai_base_url
        model = settings.ai_model
        api_key = "" if settings.ai_provider == "ollama" else settings.LLM_API_KEY
        reply = _openai_chat(
            [
                {"role": "system", "content": system_prompt},
                {"role": "system", "content": context_summary},
                *llm_messages,
            ],
            base_url=base_url,
            model=model,
            api_key=api_key,
        )
        if reply:
            return reply, settings.ai_provider

    return _rule_based(message, language, context), "rule-based"


def suggestions_for(language: str) -> list[str]:
    return SUGGESTIONS.get(language, SUGGESTIONS["en"])
