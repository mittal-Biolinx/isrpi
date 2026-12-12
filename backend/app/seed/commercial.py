"""Biolinx commercial-layer seed: product categories, research->product mapping, territories.

Territories are a starting assumption for Biolinx to edit, not facts.
"""

PRODUCT_CATEGORIES = {
    "Laboratory instruments": "General lab instruments",
    "Bioprocess consumables": "Single-use bioprocess consumables and assemblies",
    "Single-use technology": "Single-use bags, assemblies, connectors",
    "Analytical instruments": "Analytical instrumentation",
    "Microbiology instruments": "Incubators, colony counters, microbiology equipment",
    "Laboratory glassware washers": "Glassware washing systems",
    "Autoclaves": "Steam sterilisers",
    "Cleanroom consumables": "Cleanroom garments, wipes, consumables",
    "Biological indicators": "Sterilisation biological indicators",
    "Chemical indicators": "Sterilisation chemical indicators",
    "Chromatography products": "Resins, columns, systems",
    "Protein purification": "Purification consumables",
    "Cell culture consumables": "Flasks, media bags, cell culture plastics",
    "Filtration": "Filters for bioprocess and lab",
    "Laboratory services": "Validation, calibration and lab services",
    "AMC and instrument servicing": "Annual maintenance contracts",
}

# (activity, taxonomy slug or "", trigger terms, [product categories], application)
MAPPINGS = [
    ("Mammalian cell culture", "biotechnology-cell-culture", ["cell culture", "mammalian cell", "cho cells", "cell line"],
     ["Cell culture consumables", "Single-use technology"], "Cell culture consumables, single-use bags"),
    ("Bioreactor research", "biotechnology-bioprocess-engineering", ["bioreactor", "bioprocess", "fermenter", "upstream"],
     ["Bioprocess consumables", "Single-use technology"], "Bioreactor accessories and assemblies"),
    ("Monoclonal antibodies", "biotechnology-monoclonal-antibodies", ["monoclonal", "antibody", "hybridoma"],
     ["Chromatography products", "Filtration", "Single-use technology"], "Chromatography, filtration, single-use technology"),
    ("Protein purification", "biotechnology-protein-purification", ["protein purification", "chromatography", "purification"],
     ["Chromatography products", "Protein purification"], "Chromatography resins and columns"),
    ("Microbiology", "microbiology", ["microbiology", "microbial", "bacteria", "culture media"],
     ["Microbiology instruments", "Autoclaves"], "Incubators, sterilisation and microbiology consumables"),
    ("Vaccine research", "vaccine-research", ["vaccine", "vaccines", "immunization"],
     ["Bioprocess consumables", "Laboratory instruments"], "Bioprocess consumables and laboratory instruments"),
    ("Sterility testing", "microbiology-sterility-and-contamination-control", ["sterility", "bioburden", "endotoxin", "biological indicator"],
     ["Biological indicators", "Chemical indicators"], "Biological indicators and related QC products"),
    ("Laboratory glassware use", "chemistry", ["wet lab", "analytical chemistry", "glassware"],
     ["Laboratory glassware washers"], "Glassware washers"),
    ("Sterilisation research", "microbiology-sterility-and-contamination-control", ["sterilisation", "sterilization", "autoclave"],
     ["Autoclaves", "Chemical indicators"], "Autoclaves and sterilisation monitoring"),
    ("Recombinant protein production", "biotechnology-recombinant-protein-production", ["recombinant protein", "protein expression"],
     ["Protein purification", "Bioprocess consumables"], "Expression and purification consumables"),
]

TERRITORIES = {
    "North": ["Delhi", "Haryana", "Punjab", "Chandigarh", "Himachal Pradesh", "Jammu and Kashmir", "Uttarakhand", "Uttar Pradesh", "Rajasthan", "Ladakh"],
    "West": ["Maharashtra", "Gujarat", "Goa", "Madhya Pradesh", "Chhattisgarh", "Dadra and Nagar Haveli and Daman and Diu"],
    "South": ["Karnataka", "Tamil Nadu", "Kerala", "Telangana", "Andhra Pradesh", "Puducherry", "Lakshadweep"],
    "East & North-East": ["West Bengal", "Odisha", "Bihar", "Jharkhand", "Assam", "Meghalaya", "Manipur", "Mizoram", "Nagaland", "Tripura", "Arunachal Pradesh", "Sikkim", "Andaman and Nicobar Islands"],
}
