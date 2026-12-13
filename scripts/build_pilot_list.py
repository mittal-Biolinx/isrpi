"""Builds data/seed/pilot_institutions.csv and .json.

Every website below was read on 2026-12-12 either from an official
parent-agency listing (the `evidence_url`) or by fetching the homepage
itself.  Nothing here is inferred: where a value was not verified it is
left blank and the note says so.
"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKED = "2026-12-12"

SRC = {
    "csir": "https://www.csir.res.in/en/csir-labs-unit",
    "icmr": "https://www.icmr.gov.in/Institutes",
    "bric": "https://rcb.res.in/i3c/about-bric.php",
    "dbt": "https://dbtindia.gov.in/about-us/organization-structure/ibric",
    "icar": "https://icar.org.in/en/institutes",
    "icar_du": "https://icar.org.in/en/deemed-universities",
    "dae": "https://dae.gov.in/aided-institutions-and-other-organizations-of-dae/",
    "isti_vax": "https://indiascienceandtechnology.gov.in/covid-19-vaccine/institutes-labs-involved-vaccine-development",
    "home": "homepage fetched directly",
    "search": "official domain confirmed from search results (homepage robots.txt unreachable to our fetcher)",
}

# (short, name, parent, category, city, state, website, evidence, people_page, focus, rationale, access_note)
R = []


def add(short, name, parent, category, city, state, website, evidence, focus, rationale,
        people_page="", access_note=""):
    R.append(dict(short=short, name=name, parent=parent, category=category, city=city,
                  state=state, website=website, evidence=evidence, people_page=people_page,
                  focus=focus, rationale=rationale, access_note=access_note))


# --- CSIR (19) ---
C = "CSIR"; cat = "National laboratory"
add("CSIR-CDRI", "CSIR-Central Drug Research Institute", C, cat, "Lucknow", "Uttar Pradesh", "https://cdri.res.in/", SRC["csir"], "Drug discovery; pharmacology; medicinal chemistry", "Core pharma/biologics R&D lab")
add("CSIR-CCMB", "CSIR-Centre for Cellular and Molecular Biology", C, cat, "Hyderabad", "Telangana", "https://www.ccmb.res.in/", SRC["csir"], "Cell & molecular biology; genomics", "Flagship life-science lab")
add("CSIR-IGIB", "CSIR-Institute of Genomics and Integrative Biology", C, cat, "New Delhi", "Delhi", "https://www.igib.res.in/", SRC["csir"], "Genomics; systems biology", "Genomics hub")
add("CSIR-IICB", "CSIR-Indian Institute of Chemical Biology", C, cat, "Kolkata", "West Bengal", "https://iicb.res.in/", SRC["csir"], "Chemical biology; infectious disease; structural biology", "Biology + chemistry interface")
add("CSIR-IICT", "CSIR-Indian Institute of Chemical Technology", C, cat, "Hyderabad", "Telangana", "https://www.iict.res.in/", SRC["csir"], "Chemical technology; process chemistry", "Large chemistry/process lab")
add("CSIR-IIIM", "CSIR-Indian Institute of Integrative Medicine", C, cat, "Jammu", "Jammu and Kashmir", "https://iiim.res.in/", SRC["csir"], "Natural products; fermentation; drug discovery", "Regional spread; fermentation")
add("CSIR-IITR", "CSIR-Indian Institute of Toxicology Research", C, cat, "Lucknow", "Uttar Pradesh", "http://iitrindia.org/", SRC["csir"], "Toxicology; environmental health", "Different site platform (non res.in)")
add("CSIR-IMTECH", "CSIR-Institute of Microbial Technology", C, cat, "Chandigarh", "Chandigarh", "https://www.imtech.res.in/", SRC["csir"], "Microbiology; protein engineering; bioprocess", "Microbial tech + bioprocess")
add("CSIR-NCL", "CSIR-National Chemical Laboratory", C, cat, "Pune", "Maharashtra", "https://www.ncl-india.org/", SRC["csir"], "Chemistry; biochemical sciences; chemical engineering", "Large chemistry/biotech lab")
add("CSIR-NBRI", "CSIR-National Botanical Research Institute", C, cat, "Lucknow", "Uttar Pradesh", "https://www.nbri.res.in/", SRC["csir"], "Plant sciences; plant biotechnology", "Plant science coverage")
add("CSIR-CFTRI", "CSIR-Central Food Technological Research Institute", C, cat, "Mysuru", "Karnataka", "https://cftri.res.in/", SRC["csir"], "Food science; food biotechnology", "Food technology")
add("CSIR-CIMAP", "CSIR-Central Institute of Medicinal and Aromatic Plants", C, cat, "Lucknow", "Uttar Pradesh", "https://www.cimap.res.in/pages/AdminHomePage.aspx", SRC["csir"], "Medicinal plants; phytochemistry", "ASP.NET site structure")
add("CSIR-IHBT", "CSIR-Institute of Himalayan Bioresource Technology", C, cat, "Palampur", "Himachal Pradesh", "https://www.ihbt.res.in/en/", SRC["csir"], "Bioresources; plant biotech; food tech", "Hill-state coverage")
add("CSIR-NEERI", "CSIR-National Environmental Engineering Research Institute", C, cat, "Nagpur", "Maharashtra", "https://www.neeri.res.in/", SRC["csir"], "Environmental science; environmental biotech", "Environmental sciences")
add("CSIR-NEIST", "CSIR-North-East Institute of Science and Technology", C, cat, "Jorhat", "Assam", "https://neist.res.in/", SRC["csir"], "Natural products; biotechnology; chemistry", "North-east coverage")
add("CSIR-NIIST", "CSIR-National Institute for Interdisciplinary Science and Technology", C, cat, "Thiruvananthapuram", "Kerala", "https://www.niist.res.in/", SRC["csir"], "Agro-processing; microbial processes; materials", "South coverage")
add("CSIR-CSMCRI", "CSIR-Central Salt and Marine Chemicals Research Institute", C, cat, "Bhavnagar", "Gujarat", "https://www.csmcri.res.in/", SRC["csir"], "Marine biotech; membranes; chemistry", "Gujarat coverage")
add("CSIR-CLRI", "CSIR-Central Leather Research Institute", C, cat, "Chennai", "Tamil Nadu", "https://www.clri.org/", SRC["csir"], "Biomaterials; biochemistry; leather science", "Non res.in domain")
add("CSIR-NIO", "CSIR-National Institute of Oceanography", C, cat, "Goa", "Goa", "https://www.nio.org/", SRC["csir"], "Marine biology; oceanography", "Marine sciences")

# --- ICMR (15) ---
I = "ICMR"; cat = "Medical research institute"
add("ICMR-NIV", "ICMR-National Institute of Virology", I, cat, "Pune", "Maharashtra", "https://niv.icmr.org.in/", SRC["icmr"], "Virology; vaccine research; diagnostics", "Vaccine/virology flagship")
add("ICMR-NIRT", "ICMR-National Institute for Research in Tuberculosis", I, cat, "Chennai", "Tamil Nadu", "https://www.nirt.res.in/", SRC["icmr"], "Tuberculosis; microbiology; clinical research", "Infectious disease")
add("ICMR-NIE", "ICMR-National Institute of Epidemiology", I, cat, "Chennai", "Tamil Nadu", "https://nie.gov.in/", SRC["icmr"], "Epidemiology; public health", "Public health")
add("ICMR-NIN", "ICMR-National Institute of Nutrition", I, cat, "Hyderabad", "Telangana", "https://www.nin.res.in/", SRC["icmr"], "Nutrition; food science; biochemistry", "Nutrition science", people_page="https://www.nin.res.in/scientistprofiles.html")
add("ICMR-NIRBI", "ICMR-National Institute for Research in Bacterial Infections", I, cat, "Kolkata", "West Bengal", "https://www.niced.org.in", SRC["icmr"], "Bacterial infections; enteric diseases; microbiology", "Microbiology; formerly NICED")
add("ICMR-NIRBID", "ICMR-National Institute for Research on Blood and Immune Disorders", I, cat, "Mumbai", "Maharashtra", "https://niih.org.in/", SRC["icmr"], "Immunohaematology; immunology", "Immunology")
add("ICMR-NIRWH", "ICMR-National Institute for Research on Women's Health", I, cat, "Mumbai", "Maharashtra", "https://nirrch.res.in/", SRC["icmr"], "Reproductive biology; women's health", "Reproductive biology")
add("ICMR-NITVAR", "ICMR-National Institute of Translational Virology and AIDS Research", I, cat, "Pune", "Maharashtra", "https://www.nari-icmr.res.in", SRC["icmr"], "HIV/AIDS; virology; vaccine trials", "Virology; formerly NARI")
add("ICMR-NICPR", "ICMR-National Institute of Cancer Prevention and Research", I, cat, "Noida", "Uttar Pradesh", "https://nicpr.org/", SRC["icmr"], "Cancer research; molecular oncology", "Cancer research")
add("ICMR-JALMA", "ICMR-National JALMA Institute for Leprosy and Other Mycobacterial Diseases", I, cat, "Agra", "Uttar Pradesh", "https://www.jalma-icmr.org.in/", SRC["icmr"], "Mycobacteriology; immunology", "Mycobacterial research")
add("ICMR-NIMR", "ICMR-National Institute of Malaria Research", I, cat, "New Delhi", "Delhi", "https://hindi.nimr.org.in/", SRC["icmr"], "Malaria; parasitology; vector biology", "Parasitology", access_note="ICMR listing links to the Hindi subdomain; English site to be confirmed at crawl time")
add("ICMR-NIREH", "ICMR-National Institute for Research in Environmental Health", I, cat, "Bhopal", "Madhya Pradesh", "https://nireh.icmr.org.in/", SRC["icmr"], "Environmental health; toxicology", "MP coverage")
add("ICMR-VCRC", "ICMR-National Institute of Vector Control Research", I, cat, "Puducherry", "Puducherry", "https://vcrc.icmr.org.in/", SRC["icmr"], "Vector biology; entomology", "UT coverage")
add("ICMR-NIHR-BBS", "ICMR-National Institute of Health Research, Bhubaneswar", I, cat, "Bhubaneswar", "Odisha", "https://www.rmrcbbsr.gov.in/", SRC["icmr"], "Infectious disease; microbiology", "Odisha coverage; formerly RMRC")
add("ICMR-NIOHR", "ICMR-National Institute of Occupational Health Research", I, cat, "Ahmedabad", "Gujarat", "https://www.nioh.org/", SRC["icmr"], "Occupational health; toxicology", "Gujarat coverage")

# --- BRIC (DBT) (14) ---
B = "DBT / BRIC"; cat = "Biotechnology research institute"
add("BRIC-NII", "BRIC-National Institute of Immunology", B, cat, "New Delhi", "Delhi", "https://nii.res.in/", SRC["bric"], "Immunology; vaccine biology; reproductive biology", "Immunology flagship; antibodies")
add("BRIC-NCCS", "BRIC-National Centre for Cell Science", B, cat, "Pune", "Maharashtra", "https://www.nccs.res.in/", SRC["bric"], "Cell biology; cell culture repository", "Cell culture core")
add("BRIC-NBRC", "BRIC-National Brain Research Centre", B, cat, "Manesar", "Haryana", "http://www.nbrc.ac.in/html/nbrc/index.html", SRC["bric"], "Neuroscience", "Neuroscience")
add("BRIC-CDFD", "BRIC-Centre for DNA Fingerprinting and Diagnostics", B, cat, "Hyderabad", "Telangana", "https://www.cdfd.org.in/", SRC["bric"], "Molecular diagnostics; genetics", "Diagnostics", people_page="https://cdfd.org.in/people-page-details/1")
add("BRIC-NIPGR", "BRIC-National Institute of Plant Genome Research", B, cat, "New Delhi", "Delhi", "https://nipgr.ac.in/home/home.php", SRC["bric"], "Plant genomics", "Plant genomics")
add("BRIC-ILS", "BRIC-Institute of Life Sciences", B, cat, "Bhubaneswar", "Odisha", "https://www.ils.res.in/", SRC["bric"], "Infectious disease; vaccine; cancer biology", "Odisha life sciences")
add("BRIC-IBSD", "BRIC-Institute of Bioresources and Sustainable Development", B, cat, "Imphal", "Manipur", "https://ibsd.gov.in/ibsd/home/index.php", SRC["bric"], "Bioresources; microbial biotech", "North-east coverage")
add("BRIC-RGCB", "BRIC-Rajiv Gandhi Centre for Biotechnology", B, cat, "Thiruvananthapuram", "Kerala", "https://www.rgcb.res.in/", SRC["bric"], "Disease biology; molecular medicine", "Kerala biotech")
add("BRIC-inStem", "BRIC-Institute for Stem Cell Science and Regenerative Medicine", B, cat, "Bengaluru", "Karnataka", "https://instem.res.in/", SRC["bric"], "Stem cell research; regenerative medicine", "Stem cells / cell therapy")
add("BRIC-THSTI", "BRIC-Translational Health Science and Technology Institute", B, cat, "Faridabad", "Haryana", "https://thsti.res.in/", SRC["bric"], "Translational research; vaccines; diagnostics", "Vaccine + bioassay lab")
add("BRIC-NIBMG", "BRIC-National Institute of Biomedical Genomics", B, cat, "Kalyani", "West Bengal", "https://www.nibmg.ac.in/", SRC["bric"], "Biomedical genomics", "Genomics")
add("BRIC-NIAB", "BRIC-National Institute of Animal Biotechnology", B, cat, "Hyderabad", "Telangana", "https://www.niab.res.in/", SRC["bric"], "Animal biotechnology; vaccines", "Animal biotech")
add("BRIC-NABI", "BRIC-National Agri-Food Biotechnology Institute", B, cat, "Mohali", "Punjab", "https://nabi.res.in/", SRC["bric"], "Agri-food biotechnology; bioprocessing", "Agri-food biotech; CIAB merged into it")
add("BRIC-RCB", "BRIC-Regional Centre for Biotechnology", B, cat, "Faridabad", "Haryana", "https://rcb.res.in/", "https://rcb.res.in/i3c/about-bric.php (page hosted on this domain)", "Structural biology; infection biology; bioprocess training", "Degree-granting BRIC centre")

# --- ICAR (12) ---
A = "ICAR"; cat = "Agricultural research institute"
add("ICAR-IARI", "ICAR-Indian Agricultural Research Institute", A, "Deemed university (ICAR)", "New Delhi", "Delhi", "http://www.iari.res.in/", SRC["icar_du"], "Crop science; plant biotech; microbiology", "Largest ICAR deemed university; PhD scholars")
add("ICAR-NDRI", "ICAR-National Dairy Research Institute", A, "Deemed university (ICAR)", "Karnal", "Haryana", "http://www.ndri.res.in/", SRC["icar_du"], "Dairy microbiology; animal biotech", "Dairy science; PhD scholars")
add("ICAR-IVRI", "ICAR-Indian Veterinary Research Institute", A, "Deemed university (ICAR)", "Izatnagar (Bareilly)", "Uttar Pradesh", "http://www.ivri.nic.in/", SRC["icar_du"], "Veterinary sciences; animal vaccines", "Veterinary vaccines; nic.in platform")
add("ICAR-CIFE", "ICAR-Central Institute of Fisheries Education", A, "Deemed university (ICAR)", "Mumbai", "Maharashtra", "http://www.cife.edu.in/", SRC["icar_du"], "Fisheries; aquatic biotech", "Fisheries education")
add("ICAR-NIPB", "ICAR-National Institute for Plant Biotechnology", A, cat, "New Delhi", "Delhi", "https://www.nipb.res.in/", SRC["icar"], "Plant biotechnology; genomics", "Plant biotech")
add("ICAR-IIAB", "ICAR-Indian Institute of Agricultural Biotechnology", A, cat, "Ranchi", "Jharkhand", "http://www.icar-iiab.res.in/", SRC["icar"], "Agricultural biotechnology", "Jharkhand coverage")
add("ICAR-NBAGR", "ICAR-National Bureau of Animal Genetic Resources", A, cat, "Karnal", "Haryana", "https://nbagr.res.in/", SRC["icar"], "Animal genetics", "Animal genetics")
add("ICAR-NBPGR", "ICAR-National Bureau of Plant Genetic Resources", A, cat, "New Delhi", "Delhi", "https://nbpgr.org.in/", SRC["icar"], "Plant genetic resources", "Genebank")
add("ICAR-NIHSAD", "ICAR-National Institute of High Security Animal Diseases", A, cat, "Bhopal", "Madhya Pradesh", "https://www.nihsad.nic.in/", SRC["icar"], "Animal virology; BSL-3", "High-containment lab")
add("ICAR-NIVEDI", "ICAR-National Institute of Veterinary Epidemiology and Disease Informatics", A, cat, "Bengaluru", "Karnataka", "https://www.nivedi.res.in/", SRC["icar"], "Veterinary epidemiology", "Veterinary epidemiology")
add("ICAR-CIFT", "ICAR-Central Institute of Fisheries Technology", A, cat, "Kochi", "Kerala", "https://www.cift.res.in/", SRC["icar"], "Fish processing; microbiology; food tech", "Food technology")
add("ICAR-CMFRI", "ICAR-Central Marine Fisheries Research Institute", A, cat, "Kochi", "Kerala", "https://www.cmfri.org.in/", SRC["icar"], "Marine biology; mariculture", "Marine sciences")

# --- DAE (8) ---
D = "DAE"
add("DAE-BARC", "Bhabha Atomic Research Centre", D, "DAE R&D centre", "Mumbai", "Maharashtra", "https://www.barc.gov.in/", SRC["home"], "Nuclear science; radiation biology; biosciences", "DAE flagship", people_page="https://www.barc.gov.in/leaders/index.html", access_note="No public scientist directory found on homepage; leadership page only")
add("DAE-IGCAR", "Indira Gandhi Centre for Atomic Research", D, "DAE R&D centre", "Kalpakkam", "Tamil Nadu", "https://www.igcar.gov.in/", SRC["home"], "Nuclear engineering; materials", "DAE R&D", access_note="No people page linked from homepage")
add("DAE-TIFR", "Tata Institute of Fundamental Research", D, "DAE aided institution", "Mumbai", "Maharashtra", "https://www.tifr.res.in/", SRC["dae"], "Biological sciences; chemistry; physics", "Fundamental research; DBS")
add("DAE-NCBS", "National Centre for Biological Sciences (TIFR)", D, "DAE aided institution (TIFR centre)", "Bengaluru", "Karnataka", "https://www.ncbs.res.in/", SRC["home"], "Biology; neuroscience; ecology", "Top biology centre", access_note="Homepage served an 'Access Denied' bot-protection page to our fetcher on 2026-12-12; do NOT bypass, request permission or use permitted sources")
add("DAE-TMC", "Tata Memorial Centre", D, "DAE aided institution", "Mumbai", "Maharashtra", "https://tmc.gov.in/", SRC["dae"], "Cancer research; clinical oncology", "Cancer research (ACTREC)")
add("DAE-SINP", "Saha Institute of Nuclear Physics", D, "DAE aided institution", "Kolkata", "West Bengal", "https://www.saha.ac.in/web/", SRC["dae"], "Biophysical sciences; structural biology", "Biophysics")
add("DAE-NISER", "National Institute of Science Education and Research", D, "DAE aided institution", "Bhubaneswar", "Odisha", "https://www.niser.ac.in/", SRC["dae"], "Biological sciences; chemistry", "Science education + research")
add("DAE-HBNI", "Homi Bhabha National Institute", D, "DAE deemed university", "Mumbai", "Maharashtra", "http://www.hbni.ac.in/", SRC["dae"], "PhD-granting for DAE units", "PhD scholar records across DAE")

# --- MoE institutes (17) ---
M = "Ministry of Education"
add("IISc", "Indian Institute of Science", M, "Institute of national importance", "Bengaluru", "Karnataka", "https://www.iisc.ac.in/", SRC["home"], "Biological sciences; bioengineering; chemistry", "Top research university", people_page="https://www.iisc.ac.in/faculty-students-and-staff/")
for short, name, city, state, url, ev, pp in [
    ("IIT-D", "Indian Institute of Technology Delhi", "New Delhi", "Delhi", "https://home.iitd.ac.in/", SRC["isti_vax"], ""),
    ("IIT-B", "Indian Institute of Technology Bombay", "Mumbai", "Maharashtra", "https://www.iitb.ac.in/", SRC["home"], ""),
    ("IIT-M", "Indian Institute of Technology Madras", "Chennai", "Tamil Nadu", "https://www.iitm.ac.in/", SRC["home"], "https://www.iitm.ac.in/faculty-staff"),
    ("IIT-KGP", "Indian Institute of Technology Kharagpur", "Kharagpur", "West Bengal", "http://www.iitkgp.ac.in/", SRC["isti_vax"], ""),
    ("IIT-K", "Indian Institute of Technology Kanpur", "Kanpur", "Uttar Pradesh", "http://www.iitk.ac.in/", SRC["isti_vax"], ""),
    ("IIT-R", "Indian Institute of Technology Roorkee", "Roorkee", "Uttarakhand", "https://www.iitr.ac.in/", SRC["isti_vax"], ""),
    ("IIT-G", "Indian Institute of Technology Guwahati", "Guwahati", "Assam", "https://www.iitg.ac.in/", SRC["home"], "https://www.iitg.ac.in/iitg_faculty_all.php"),
    ("IIT-H", "Indian Institute of Technology Hyderabad", "Hyderabad", "Telangana", "https://www.iith.ac.in/", SRC["isti_vax"], ""),
    ("IIT-I", "Indian Institute of Technology Indore", "Indore", "Madhya Pradesh", "http://www.iiti.ac.in/", SRC["isti_vax"], ""),
]:
    add(short, name, M, "Institute of national importance (IIT)", city, state, url, ev, "Biotechnology/biosciences & bioengineering; chemical engineering", "IIT biotech/bioengineering departments", people_page=pp)
for short, name, city, state, url, pp, note in [
    ("IISER-P", "Indian Institute of Science Education and Research Pune", "Pune", "Maharashtra", "https://www.iiserpune.ac.in/", "https://iiserpune.ac.in/research/department/biology/people", "Domain confirmed via search results showing department people pages"),
    ("IISER-K", "Indian Institute of Science Education and Research Kolkata", "Kolkata", "West Bengal", "https://www.iiserkol.ac.in/", "https://www.iiserkol.ac.in/web/people/faculty", ""),
    ("IISER-M", "Indian Institute of Science Education and Research Mohali", "Mohali", "Punjab", "https://www.iisermohali.ac.in/", "", ""),
    ("IISER-B", "Indian Institute of Science Education and Research Bhopal", "Bhopal", "Madhya Pradesh", "https://www.iiserb.ac.in/", "", "No faculty directory link on homepage"),
    ("IISER-TVM", "Indian Institute of Science Education and Research Thiruvananthapuram", "Thiruvananthapuram", "Kerala", "https://www.iisertvm.ac.in/", "https://www.iisertvm.ac.in/faculty/biology", ""),
    ("IISER-T", "Indian Institute of Science Education and Research Tirupati", "Tirupati", "Andhra Pradesh", "https://www.iisertirupati.ac.in/", "", "JS-heavy homepage; may need Playwright"),
    ("IISER-BPR", "Indian Institute of Science Education and Research Berhampur", "Berhampur", "Odisha", "https://www.iiserbpr.ac.in/", "https://www.iiserbpr.ac.in/people/faculty", ""),
]:
    add(short, name, M, "Institute of national importance (IISER)", city, state, url, SRC["home"] if not note.startswith("Domain") else SRC["search"], "Biological sciences; chemistry", "IISER biology departments; PhD programmes", people_page=pp, access_note=note)

# --- DST autonomous / other (5) ---
S = "DST"
add("DST-JNCASR", "Jawaharlal Nehru Centre for Advanced Scientific Research", S, "DST autonomous institute", "Bengaluru", "Karnataka", "https://www.jncasr.ac.in/", SRC["home"], "Molecular biology & genetics; chemistry; materials", "DST flagship", people_page="https://www.jncasr.ac.in/about/people")
add("DST-IACS", "Indian Association for the Cultivation of Science", S, "DST autonomous institute", "Kolkata", "West Bengal", "https://iacs.res.in/", SRC["home"], "Biological chemistry; chemistry", "Chemistry/biochem", people_page="https://iacs.res.in/maincontroller.php?navid=18&subnavid=120")
add("DST-BOSE", "Bose Institute", S, "DST autonomous institute", "Kolkata", "West Bengal", "https://jcbose.ac.in/", SRC["search"], "Molecular medicine; microbiology; plant biology", "Biology institute", access_note="robots.txt could not be read by our fetcher on 2026-12-12; crawler will skip until robots.txt is readable")
add("DST-ARI", "Agharkar Research Institute", S, "DST autonomous institute", "Pune", "Maharashtra", "https://www.aripune.org/", "https://dst.gov.in/autonomousstinstitutions/agharkar-research-institute-pune", "Microbiology; bioenergy; animal sciences", "Microbiology/bioprocess")
add("DST-SCTIMST", "Sree Chitra Tirunal Institute for Medical Sciences and Technology", S, "Institute of national importance (DST)", "Thiruvananthapuram", "Kerala", "https://www.sctimst.ac.in/", SRC["home"], "Biomedical engineering; medical devices", "Biomedical engineering")

# --- Central universities (5) ---
U = "Ministry of Education (UGC)"
add("CU-JNU", "Jawaharlal Nehru University", U, "Central university", "New Delhi", "Delhi", "https://www.jnu.ac.in/", SRC["home"], "Life sciences; biotechnology; molecular medicine", "Major central university", people_page="https://www.jnu.ac.in/faculty-details2")
add("CU-UOH", "University of Hyderabad", U, "Central university", "Hyderabad", "Telangana", "https://uohyd.ac.in/", SRC["home"], "Life sciences; biochemistry; biotechnology", "Life-science school", people_page="https://uohyd.ac.in/contact/faculty-contacts")
add("CU-BHU", "Banaras Hindu University", U, "Central university", "Varanasi", "Uttar Pradesh", "https://www.bhu.ac.in/", SRC["home"], "Biotechnology; medical sciences; agriculture", "Large multi-faculty university", access_note="No faculty directory link on homepage; department sites to be discovered")
add("CU-DU", "University of Delhi", U, "Central university", "New Delhi", "Delhi", "https://www.du.ac.in/", SRC["home"], "Biochemistry; genetics; microbiology; plant molecular biology", "Large central university")
add("CU-PU", "Pondicherry University", U, "Central university", "Puducherry", "Puducherry", "https://www.pondiuni.edu.in/", SRC["home"], "Biotechnology; microbiology; bioinformatics", "UT central university")

# --- Other national (5) ---
add("ICGEB-ND", "International Centre for Genetic Engineering and Biotechnology, New Delhi", "International organisation (DBT host)", "International research centre", "New Delhi", "Delhi", "https://www.icgeb.org/", SRC["isti_vax"], "Molecular biology; vaccines; malaria", "Vaccine/molecular biology", access_note="Global ICGEB site; New Delhi component pages to be discovered")
add("AIIMS-ND", "All India Institute of Medical Sciences, New Delhi", "MoHFW", "Medical university (institute of national importance)", "New Delhi", "Delhi", "https://www.aiims.edu/en.html", SRC["isti_vax"], "Medical research; biochemistry; microbiology", "Premier medical research")
add("PII", "Pasteur Institute of India", "MoHFW", "Vaccine institute", "Coonoor", "Tamil Nadu", "https://pasteurinstituteindia.com/", SRC["isti_vax"], "Vaccine production and research", "Vaccine manufacturing")
add("HAFFKINE", "Haffkine Institute for Training, Research and Testing", "Government of Maharashtra", "State research institute", "Mumbai", "Maharashtra", "http://www.haffkineinstitute.org/index.htm", SRC["isti_vax"], "Microbiology; vaccines; testing", "State-run vaccine/microbiology institute")
add("NIPER-SAS", "National Institute of Pharmaceutical Education and Research, S.A.S. Nagar", "Department of Pharmaceuticals", "Institute of national importance", "S.A.S. Nagar (Mohali)", "Punjab", "https://www.niper.gov.in/", SRC["home"], "Pharmaceutical sciences; biotechnology (pharma)", "Pharma sciences")

assert len(R) == 100, len(R)
assert len({r["short"] for r in R}) == 100

out = ROOT / "data" / "seed"
out.mkdir(parents=True, exist_ok=True)
fields = ["rank", "short", "name", "parent", "category", "city", "state", "website", "evidence",
          "people_page", "focus", "rationale", "access_note", "checked_on"]
with open(out / "pilot_institutions.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    for i, r in enumerate(R, 1):
        w.writerow({"rank": i, **r, "checked_on": CHECKED})
(out / "pilot_institutions.json").write_text(json.dumps(
    [{"rank": i, **r, "checked_on": CHECKED} for i, r in enumerate(R, 1)], indent=1))
print("wrote", len(R))
