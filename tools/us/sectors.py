"""Plain sector names for US companies, in place of the SEC's industry codes ("Prepackaged Software" becomes "Software").

The first rule whose words appear in the SEC label wins, so the more specific rules come first."""
import re

RULES = [
    ("Real estate trusts", ["real estate investment trust"]),
    ("Banks", ["commercial bank", "savings institution", "national bank"]),
    ("Insurance", ["insurance", "hospital & medical service plans"]),
    ("Brokers and exchanges", ["security", "commodity brokers"]),
    ("Asset management", ["investment advice"]),
    ("Lending and payments", ["credit", "finance services", "mortgage bankers", "loan"]),
    ("Software", ["prepackaged software", "computer programming", "data processing", "computer integrated systems", "computer processing"]),
    ("Semiconductors", ["semiconductor", "printed circuit"]),
    ("Electrical equipment", ["electronic & other electrical"]),
    ("Computers and hardware", ["computer", "electronic computers", "household audio"]),
    ("Pharmaceuticals", ["pharmaceutical", "biological products", "diagnostic substances"]),
    ("Healthcare services", ["medical laboratories", "hospitals", "commercial physical & biological research", "testing laboratories"]),
    ("Medical devices", ["surgical", "medical instruments", "orthopedic", "x-ray", "electromedical", "ophthalmic", "laboratory analytical"]),
    ("Utilities", ["electric services", "electric & other services", "gas & other services", "natural gas distribution", "natural gas transm", "water supply"]),
    ("Oil and gas", ["crude petroleum", "petroleum refining", "oil & gas", "pipe lines", "oil royalty", "mineral royalty"]),
    ("Aerospace and defence", ["aircraft", "guided missiles", "search, detection", "ordnance"]),
    ("Machinery", ["construction machinery", "materials handling", "machinery", "pumps", "engines", "bearings", "fans", "refrig", "railroad equipment", "ship & boat"]),
    ("Mining", ["ores", "metal mining", "mining &", "quarrying"]),
    ("Metals", ["steel", "nonferrous", "metal cans", "metals service"]),
    ("Chemicals", ["chemical", "plastic materials", "paints", "fats & oils"]),
    ("Telecom", ["telephone communications", "radiotelephone", "communications services", "telephone & telegraph"]),
    ("Communications equipment", ["communications equipment"]),
    ("Media", ["broadcasting", "cable & other pay television", "publishing", "advertising", "video tape", "amusement", "recreation"]),
    ("Autos", ["motor vehicle", "auto dealers", "auto & home supply"]),
    ("Restaurants", ["eating"]),
    ("Hotels and travel", ["hotels", "air transportation", "air courier"]),
    ("Transport", ["railroad", "trucking", "water transportation", "transportation", "freight", "equipment rental", "leasing"]),
    ("Retail", ["retail"]),
    ("Wholesale", ["wholesale"]),
    ("Food and drink", ["beverages", "soft drinks", "malt beverages", "food", "grain mill", "sugar", "poultry", "agricultural production", "canned"]),
    ("Tobacco", ["cigarettes"]),
    ("Household and personal goods", ["soap", "perfumes", "cosmetics", "household appliances", "games, toys", "footwear", "apparel", "garments", "leather", "cutlery"]),
    ("Building and construction", ["construction", "contractors", "operative builders", "cement", "electrical work", "dwellings", "building materials", "lumber"]),
    ("Real estate", ["real estate", "nonresidential buildings"]),
    ("Electrical equipment", ["electrical", "electronic", "instruments", "measuring", "controlling", "auto controls", "optical"]),
    ("Packaging and paper", ["paper", "containers", "boxes"]),
    ("Waste and environment", ["refuse", "hazardous waste"]),
    ("Business services", ["business services", "consulting", "engineering, accounting", "detective", "agents"]),
    ("Industrial goods", ["rubber", "plastics products", "fabricated metal", "manufacturing", "wire"]),
]


def plain(label):
    s = re.sub(r"\s+", " ", (label or "")).lower()
    if not s:
        return None
    for name, words in RULES:
        if any(re.search(r"\b" + re.escape(w), s) for w in words):
            return name
    return "Other"
