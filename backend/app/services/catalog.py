"""Seeded reference data: business categories, opportunity templates, schemes.

Investment/revenue figures are clearly demonstration baselines used only to
*bootstrap* planning estimates; every surfaced figure is labelled as an estimate
with its assumptions and confidence in the API response.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import BusinessCategory, BusinessOpportunity, GovernmentScheme

CATEGORIES = [
    ("agriculture", "Agriculture", "ಕೃಷಿ", "कृषि", "sprout",
     "Crop production, agri-inputs and post-harvest services."),
    ("dairy", "Dairy Farming", "ಹಾಲು ಉತ್ಪಾದನೆ", "डेयरी फार्मिंग", "milk",
     "Milk production and village-level dairy collection."),
    ("poultry", "Poultry Farming", "ಕೋಳಿ ಸಾಕಣೆ", "मुर्गी पालन", "bird",
     "Broiler and layer poultry enterprises."),
    ("fisheries", "Fisheries", "ಮೀನುಗಾರಿಕೆ", "मत्स्य पालन", "fish",
     "Aquaculture and fish retail."),
    ("grocery", "Grocery and Retail", "ಕಿರಾಣಿ ಮತ್ತು ಚಿಲ್ಲರೆ", "किराना एवं खुदरा", "shopping-basket",
     "Kirana stores and daily-need retail."),
    ("textile", "Textile and Garments", "ಬಟ್ಟೆ ಮತ್ತು ಉಡುಪು", "वस्त्र एवं परिधान", "shirt",
     "Fabric trading, garments and tailoring units."),
    ("food_processing", "Food Processing", "ಆಹಾರ ಸಂಸ್ಕರಣೆ", "खाद्य प्रसंस्करण", "factory",
     "Milling, pickling, packaging and value addition."),
    ("manufacturing", "Small Manufacturing", "ಸಣ್ಣ ತಯಾರಿಕೆ", "लघु विनिर्माण", "hammer",
     "Light fabrication and micro-manufacturing."),
    ("tailoring", "Tailoring", "ಹೊಲಿಗೆ", "दर्जी", "scissors",
     "Stitching and alteration services."),
    ("automobile", "Automobile Services", "ಆಟೋಮೊಬೈಲ್ ಸೇವೆ", "ऑटोमोबाइल सेवाएं", "car",
     "Repair, servicing and spare parts."),
    ("electronics_repair", "Electronics Repair", "ಎಲೆಕ್ಟ್ರಾನಿಕ್ಸ್ ದುರಸ್ತಿ", "इलेक्ट्रॉनिक्स मरम्मत", "circuit-board",
     "Appliance and electronics repair."),
    ("mobile_computer", "Mobile and Computer Services", "ಮೊಬೈಲ್ ಮತ್ತು ಕಂಪ್ಯೂಟರ್ ಸೇವೆ", "मोबाइल एवं कंप्यूटर सेवाएं", "smartphone",
     "Mobile repair, DTP, printing and digital services."),
    ("transportation", "Transportation", "ಸಾರಿಗೆ", "परिवहन", "truck",
     "Goods and passenger transport micro-enterprises."),
    ("healthcare", "Healthcare Services", "ಆರೋಗ್ಯ ಸೇವೆ", "स्वास्थ्य सेवाएं", "heart-pulse",
     "Pharmacy, diagnostics and primary care support."),
    ("beauty", "Beauty and Personal Care", "ಸೌಂದರ್ಯ ಸೇವೆ", "सौंदर्य सेवाएं", "sparkles",
     "Salon and personal care services."),
    ("other", "Other Micro Enterprises", "ಇತರೆ ಸೂಕ್ಷ್ಮ ಉದ್ಯಮ", "अन्य सूक्ष्म उद्यम", "store",
     "Other village-level micro-enterprises."),
]

# demo baseline params: (category, name, min_inv, max_inv, monthly_rev, margin, risk, resources)
OPPORTUNITIES = [
    ("dairy", "Milk Collection & Dairy Unit", 250000, 900000, 120000, 0.18, "low",
     ["Milk collection equipment", "Cold storage", "Cooperative tie-up"]),
    ("poultry", "Layer Poultry Unit", 200000, 700000, 95000, 0.20, "medium",
     ["Poultry shed", "Feed supply", "Vaccination plan"]),
    ("grocery", "Rural Grocery & Daily Needs Store", 150000, 600000, 110000, 0.12, "low",
     ["Shop space", "Wholesale supplier", "Inventory capital"]),
    ("food_processing", "Spice & Grain Processing Unit", 300000, 1500000, 160000, 0.22, "medium",
     ["Processing machinery", "Packaging", "Licensing"]),
    ("tailoring", "Tailoring & Boutique Unit", 100000, 400000, 55000, 0.30, "low",
     ["Sewing machines", "Trained tailor", "Fabric supplier"]),
    ("mobile_computer", "Mobile & Digital Services Centre", 120000, 500000, 65000, 0.28, "medium",
     ["Tools", "Spare parts", "Certification"]),
    ("automobile", "Two-Wheeler Service Garage", 250000, 800000, 90000, 0.24, "medium",
     ["Lift/tools", "Mechanic", "Spare parts"]),
    ("agriculture", "Farm Equipment Rental Service", 400000, 1500000, 140000, 0.26, "medium",
     ["Tractor/rotavator", "Operator", "Maintenance fund"]),
    ("fisheries", "Fish Retail & Aquaculture", 200000, 800000, 100000, 0.20, "high",
     ["Pond/collection", "Cold chain", "Market linkage"]),
    ("beauty", "Village Beauty & Salon Centre", 80000, 350000, 45000, 0.32, "low",
     ["Salon equipment", "Skilled stylist", "Hygiene setup"]),
    ("textile", "Garment Trading & Stitching Unit", 150000, 600000, 80000, 0.22, "medium",
     ["Fabric stock", "Stitching unit", "Tailors"]),
    ("healthcare", "Rural Pharmacy & Diagnostics Point", 200000, 900000, 120000, 0.18, "medium",
     ["Licence", "Pharmacist", "Diagnostics tie-up"]),
    ("transportation", "Goods Transport Micro-Fleet", 350000, 2000000, 160000, 0.20, "high",
     ["Vehicle", "Driver", "Permits & insurance"]),
    ("electronics_repair", "Electronics & Appliance Repair", 100000, 450000, 60000, 0.30, "low",
     ["Tools", "Spares", "Certified technician"]),
    ("manufacturing", "Micro Fabrication Workshop", 300000, 1200000, 130000, 0.20, "medium",
     ["Machinery", "Workshop space", "Skilled labour"]),
]

SCHEMES = [
    dict(
        code="micro_finance",
        name="Micro Finance Scheme",
        description=(
            "For micro-enterprises with a total project cost up to ₹1,40,000. "
            "Beneficiary contributes 10%; institutional loan up to ₹1,25,000."
        ),
        min_project_cost=0,
        max_project_cost=140000,
        max_loan_amount=125000,
        interest_rate=6.5,
        tenure_years=3,
        moratorium_months=3,
        beneficiary_contribution_pct=0.10,
    ),
    dict(
        code="term_loan",
        name="Term Loan Scheme",
        description=(
            "For projects above ₹1,40,000 up to ₹50,00,000. "
            "Beneficiary contributes 10%; institutional loan up to ₹45,00,000."
        ),
        min_project_cost=140000,
        max_project_cost=5000000,
        max_loan_amount=4500000,
        interest_rate=8.0,
        tenure_years=7,
        moratorium_months=6,
        beneficiary_contribution_pct=0.10,
    ),
]


def seed(db: Session) -> None:
    if not db.query(BusinessCategory).first():
        for slug, name, kn, hi, icon, desc in CATEGORIES:
            db.add(
                BusinessCategory(
                    slug=slug, name=name, name_kn=kn, name_hi=hi, icon=icon,
                    description=desc, is_demo=True,
                )
            )
    if not db.query(BusinessOpportunity).first():
        for cat, name, minv, maxv, rev, margin, risk, res in OPPORTUNITIES:
            db.add(
                BusinessOpportunity(
                    category_slug=cat, name=name, name_kn="", name_hi="",
                    min_investment=minv, max_investment=maxv,
                    base_monthly_revenue=rev, base_margin=margin,
                    risk_level=risk, required_resources=res, is_demo=True,
                    description="Demonstration baseline used for planning estimates.",
                )
            )
    if not db.query(GovernmentScheme).first():
        for s in SCHEMES:
            db.add(GovernmentScheme(**s))
    db.commit()
