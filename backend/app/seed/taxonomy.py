"""Hierarchical scientific taxonomy with search synonyms.

Format: top-level name -> (synonyms, {sub name: synonyms}).
Synonyms are lower-case phrases used both for classification (matching a
researcher's documented interests) and for query expansion in search.
Curators can extend the taxonomy from the admin API.
"""

TAXONOMY: dict[str, tuple[list[str], dict[str, list[str]]]] = {
    "Biotechnology": (["biotechnology", "biotech"], {
        "Industrial biotechnology": ["industrial biotechnology", "white biotechnology", "biocatalysis", "enzyme technology"],
        "Medical biotechnology": ["medical biotechnology", "biomedical biotechnology"],
        "Agricultural biotechnology": ["agricultural biotechnology", "crop biotechnology", "transgenic crops"],
        "Environmental biotechnology": ["environmental biotechnology", "bioremediation", "wastewater treatment"],
        "Bioprocess engineering": ["bioprocess", "bioprocess engineering", "bioprocess technology", "bioreactor", "bioreactors", "upstream processing", "downstream processing", "scale-up"],
        "Fermentation technology": ["fermentation", "fermentation technology", "fermenter", "microbial fermentation"],
        "Recombinant protein production": ["recombinant protein", "recombinant proteins", "protein expression", "heterologous expression", "expression system"],
        "Cell culture": ["cell culture", "mammalian cell culture", "tissue culture", "cell line", "cell lines", "cho cells", "animal cell culture", "cell culture technology"],
        "Gene expression": ["gene expression", "gene regulation", "transcriptional regulation"],
        "Biologics manufacturing": ["biologics", "biologics manufacturing", "biomanufacturing", "biosimilar", "biosimilars"],
        "Protein purification": ["protein purification", "chromatography", "affinity chromatography", "ion exchange chromatography", "size exclusion chromatography", "hplc", "fplc", "purification"],
        "Monoclonal antibodies": ["monoclonal antibody", "monoclonal antibodies", "mab", "mabs", "hybridoma", "antibody engineering", "therapeutic antibodies"],
    }),
    "Molecular Biology": (["molecular biology"], {
        "DNA replication and repair": ["dna repair", "dna replication", "genome stability"],
        "RNA biology": ["rna biology", "non-coding rna", "microrna", "mirna", "rna splicing"],
        "Molecular cloning": ["molecular cloning", "cloning", "pcr", "qpcr"],
        "Gene editing": ["crispr", "gene editing", "genome editing", "cas9"],
    }),
    "Microbiology": (["microbiology", "microbial", "microbes", "microorganisms"], {
        "Bacteriology": ["bacteriology", "bacterial pathogenesis", "bacteria"],
        "Virology": ["virology", "virus", "viruses", "viral"],
        "Mycology": ["mycology", "fungi", "fungal"],
        "Antimicrobial resistance": ["antimicrobial resistance", "amr", "antibiotic resistance", "drug resistance"],
        "Industrial microbiology": ["industrial microbiology", "applied microbiology"],
        "Sterility and contamination control": ["sterility testing", "sterilisation", "sterilization", "bioburden", "endotoxin", "contamination control", "biological indicator", "autoclave"],
    }),
    "Immunology": (["immunology", "immune", "immunity"], {
        "Innate immunity": ["innate immunity", "inflammation", "macrophage"],
        "Adaptive immunity": ["adaptive immunity", "t cell", "b cell", "t cells", "b cells"],
        "Immunotherapy": ["immunotherapy", "car-t", "car t", "checkpoint"],
        "Immunodiagnostics": ["immunodiagnostics", "elisa", "immunoassay"],
    }),
    "Cell Biology": (["cell biology", "cellular biology"], {
        "Cell signalling": ["cell signalling", "cell signaling", "signal transduction"],
        "Cell cycle": ["cell cycle", "cell division", "mitosis"],
        "Cell death": ["apoptosis", "autophagy", "cell death"],
        "Imaging and microscopy": ["microscopy", "imaging", "confocal", "flow cytometry"],
    }),
    "Biochemistry": (["biochemistry", "biochemical"], {
        "Enzymology": ["enzymology", "enzyme kinetics", "enzymes"],
        "Metabolism": ["metabolism", "metabolic"],
        "Protein biochemistry": ["protein biochemistry", "protein folding", "protein chemistry"],
    }),
    "Genetics": (["genetics", "genetic"], {
        "Human genetics": ["human genetics", "medical genetics", "genetic disorders"],
        "Population genetics": ["population genetics", "evolutionary genetics"],
        "Plant genetics": ["plant genetics", "plant breeding", "molecular breeding"],
    }),
    "Genomics": (["genomics", "genome", "genomic"], {
        "Sequencing": ["next generation sequencing", "ngs", "sequencing", "whole genome sequencing"],
        "Bioinformatics": ["bioinformatics", "computational biology", "systems biology"],
        "Transcriptomics": ["transcriptomics", "rna-seq", "single cell"],
        "Metagenomics": ["metagenomics", "microbiome"],
    }),
    "Proteomics": (["proteomics", "proteome"], {
        "Mass spectrometry": ["mass spectrometry", "lc-ms", "maldi"],
    }),
    "Structural Biology": (["structural biology"], {
        "X-ray crystallography": ["crystallography", "x-ray crystallography", "protein crystallography"],
        "Cryo-EM": ["cryo-em", "cryo electron microscopy"],
        "NMR": ["nmr", "nuclear magnetic resonance"],
    }),
    "Pharmaceutical Sciences": (["pharmaceutical sciences", "pharmaceutics", "pharmacy"], {
        "Drug discovery": ["drug discovery", "drug development", "lead optimisation", "lead optimization"],
        "Medicinal chemistry": ["medicinal chemistry"],
        "Pharmacology": ["pharmacology", "pharmacokinetics", "toxicology"],
        "Drug delivery": ["drug delivery", "formulation"],
        "Quality control and analytics": ["quality control", "analytical method", "method validation", "gmp"],
    }),
    "Biopharmaceuticals": (["biopharmaceuticals", "biopharmaceutical", "biotherapeutics"], {
        "Therapeutic proteins": ["therapeutic proteins", "biotherapeutics"],
    }),
    "Vaccine Research": (["vaccine", "vaccines", "vaccinology", "immunization", "vaccine development"], {
        "Vaccine development": ["vaccine development", "vaccine candidate", "subunit vaccine", "mrna vaccine"],
        "Vaccine manufacturing": ["vaccine production", "vaccine manufacturing"],
    }),
    "Cancer Research": (["cancer", "oncology", "tumour", "tumor"], {
        "Cancer biology": ["cancer biology", "tumour biology", "tumor biology"],
        "Cancer therapeutics": ["cancer therapeutics", "anticancer", "chemotherapy"],
    }),
    "Stem Cell Research": (["stem cell", "stem cells", "regenerative medicine"], {
        "Induced pluripotent stem cells": ["ipsc", "induced pluripotent"],
        "Tissue engineering": ["tissue engineering", "scaffold", "organoid", "organoids"],
    }),
    "Cell and Gene Therapy": (["cell therapy", "gene therapy", "cell and gene therapy"], {
        "Viral vectors": ["viral vector", "aav", "lentiviral"],
    }),
    "Agricultural Biotechnology": (["agricultural biotechnology", "agri biotech", "crop improvement"], {
        "Plant tissue culture": ["plant tissue culture", "micropropagation"],
        "Molecular plant breeding": ["marker assisted selection", "molecular breeding"],
    }),
    "Food Science": (["food science", "food technology", "food processing", "nutrition"], {
        "Food microbiology": ["food microbiology", "food safety"],
        "Nutrition": ["nutrition", "nutritional"],
    }),
    "Environmental Sciences": (["environmental science", "environmental sciences", "ecology", "environment"], {
        "Pollution": ["pollution", "air quality", "water quality"],
        "Climate": ["climate change", "climate"],
    }),
    "Chemistry": (["chemistry", "chemical"], {
        "Organic chemistry": ["organic chemistry", "organic synthesis", "synthetic chemistry"],
        "Analytical chemistry": ["analytical chemistry", "spectroscopy", "chromatography"],
        "Physical chemistry": ["physical chemistry"],
        "Inorganic chemistry": ["inorganic chemistry", "coordination chemistry"],
    }),
    "Chemical Engineering": (["chemical engineering"], {
        "Process engineering": ["process engineering", "reaction engineering", "separation processes", "membrane separation"],
    }),
    "Nanotechnology": (["nanotechnology", "nanoparticles", "nanomaterials", "nano"], {
        "Nanomedicine": ["nanomedicine"],
    }),
    "Materials Science": (["materials science", "materials", "polymers"], {
        "Biomaterials": ["biomaterials", "biomaterial", "hydrogels"],
    }),
    "Biomedical Engineering": (["biomedical engineering", "bioengineering", "medical devices"], {
        "Biosensors": ["biosensor", "biosensors", "diagnostics device"],
    }),
    "Medical Research": (["medical research", "clinical research", "medicine", "clinical"], {
        "Infectious diseases": ["infectious disease", "infectious diseases", "tuberculosis", "malaria", "hiv"],
        "Clinical trials": ["clinical trial", "clinical trials"],
        "Diagnostics": ["diagnostics", "molecular diagnostics"],
    }),
    "Public Health": (["public health", "epidemiology", "global health"], {
        "Epidemiology": ["epidemiology", "surveillance"],
    }),
    "Veterinary Sciences": (["veterinary", "animal health", "animal science", "livestock"], {
        "Veterinary vaccines": ["veterinary vaccine", "animal vaccine"],
        "Animal biotechnology": ["animal biotechnology"],
    }),
    "Plant Sciences": (["plant science", "plant sciences", "botany", "plant biology"], {
        "Plant physiology": ["plant physiology", "abiotic stress"],
        "Plant pathology": ["plant pathology", "plant disease"],
    }),
    "Neuroscience": (["neuroscience", "neurobiology", "brain"], {
        "Neurodegeneration": ["neurodegeneration", "alzheimer", "parkinson"],
    }),
    "Other scientific disciplines": ([], {
        "Physics": ["physics"],
        "Mathematics": ["mathematics"],
        "Earth sciences": ["geology", "earth science", "oceanography"],
    }),
}


def slugify(s: str) -> str:
    out = "".join(c.lower() if c.isalnum() else "-" for c in s)
    while "--" in out:
        out = out.replace("--", "-")
    return out.strip("-")
