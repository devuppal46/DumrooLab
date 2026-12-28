"""Local mappings for the supplied RxNorm and lab codes. No network calls."""

import re


# Each entry covers one or more strengths or forms of the same ingredients.
# Combination products retain all active ingredients as separate search terms.
DRUG_CODES = {
    "leuprolide": "752899",
    "docetaxel": "1860480",
    "epinephrine": "1660014 1870230",
    "epoetin alfa": "205923",
    "morphine": "1732136",
    "heparin": "1659263",
    "medroxyprogesterone acetate": "1000126",
    "alfentanil": "1723208",
    "doxorubicin": "1790099",
    "fentanyl": "1735006",
    "furosemide": "1719286 313988",
    "oxaliplatin": "1736776",
    "epirubicin": "1732186",
    "propofol": "1808217",
    "zoledronic acid": "1114085",
    "cefaclor": "309043 309045",
    "fluticasone propionate": "895994",
    "ethinyl estradiol + norelgestromin": "1534809",
    "ondansetron": "1740467",
    "ciprofloxacin": "1665227",
    "donepezil + memantine": "1599803",
    "metformin": "860975",
    "nicotine": "198031",
    "amiodarone": "834357",
    "liraglutide": "897122",
    "sufentanil": "1809104",
    "fulvestrant": "727762",
    "hyaluronidase-oysk + trastuzumab": "2119714",
    "fluticasone propionate + salmeterol": "896209",
    "oxycodone": "1860154",
    "acetaminophen": "313820 313782",
    "acetaminophen + dextromethorphan + doxylamine": "1043400",
    "acetaminophen + hydrocodone": "856987 856980 857005",
    "acetaminophen + oxycodone": "1049221 1049635",
    "alendronic acid": "904419",
    "allopurinol": "197319",
    "alteplase": "1804799",
    "amlodipine": "197361 308136",
    "amoxicillin + clavulanate": "562251",
    "amoxicillin": "308182 308192",
    "ampicillin": "789980",
    "aspirin": "243670",
    "astemizole": "197378",
    "atorvastatin": "259255",
    "atropine": "1190795",
    "calcium carbonate + cholecalciferol + vitamin k": "1362805",
    "norethindrone": "748962 831533 757594",
    "captopril": "833036",
    "carbamazepine": "308971",
    "cefuroxime": "309097",
    "chlorpheniramine": "477045 1363309",
    "cisplatin": "1736854",
    "clopidogrel": "309362",
    "colchicine": "197541",
    "cyclophosphamide": "1734919",
    "diazepam": "197591 309845",
    "digoxin": "197604",
    "donepezil": "997223 1100184",
    "doxycycline": "1650142 1652673",
    "ethinyl estradiol + norethindrone acetate + ferrous fumarate": "1359133",
    "etonogestrel": "389221",
    "etoposide": "1734340",
    "fluoxetine": "310385",
    "fexofenadine": "997488 997501",
    "galantamine": "310436",
    "hydrochlorothiazide": "310798",
    "hydrocortisone": "106258",
    "ibuprofen": "198405 310965",
    "insulin lispro": "865098",
    "isoflurane": "542347",
    "levonorgestrel": "1856546 1366343 1605257 807283",
    "leucovorin": "1803932",
    "ethinyl estradiol + levonorgestrel": "748879 749762",
    "levothyroxine": "966222",
    "loratadine": "311372 665078",
    "memantine": "996740",
    "meperidine": "861467",
    "mestranol + norethynodrel": "235389",
    "methotrexate": "105585",
    "methylphenidate": "1091392",
    "midazolam": "311700",
    "milnacipran": "833135",
    "albuterol": "2123111",
    "nitrofurantoin": "311995 311989",
    "naproxen": "198014 849574",
    "dienogest + estradiol valerate": "978950",
    "nitroglycerin": "705129",
    "mestranol + norethindrone": "749882",
    "ethinyl estradiol + etonogestrel": "1367439",
    "ethinyl estradiol + norgestimate": "749785 751905",
    "paclitaxel": "583214",
    "pancreatin": "198767",
    "penicillin g": "105078",
    "penicillin v": "834061 834102",
    "phenazopyridine": "1094107",
    "piperacillin + tazobactam": "1659149",
    "dornase alfa": "205532",
    "rocuronium": "1234995",
    "sertraline": "312938",
    "simvastatin": "314231 312961",
    "sodium chloride": "313002",
    "tacrine": "313185",
    "tamoxifen": "198240",
    "terfenadine": "141918",
    "verapamil": "897718",
    "abemaciclib": "1946840",
    "vitamin b12": "2001499",
    "warfarin": "855332",
    "drospirenone + ethinyl estradiol": "748856",
    "atomoxetine": "608139",
    "canagliflozin": "1373463",
    "carvedilol": "200033",
    "cetirizine": "1014678 1014676",
    "clonazepam": "204892",
    "cyclosporine": "241834",
    "desflurane": "562366",
    "diphenhydramine": "1049630",
    "duloxetine": "596926",
    "exemestane": "310261",
    "ferrous sulfate": "310325",
    "insulin isophane human + regular insulin human": "106892",
    "letrozole": "200064",
    "lisinopril": "314076 314077",
    "losartan": "979492",
    "neratinib": "1940648",
    "palbociclib": "1601380",
    "prednisone": "312615 312617",
    "pregabalin": "483438",
    "remifentanil": "1729584",
    "ribociclib": "1873983",
    "sacubitril + valsartan": "1656354",
}

LAB_CODES = {
    "%": "10230-1 19926-5 20570-8 2502-3 2708-6 30385-9 4544-3 4548-4 59576-9 66519-0 66524-0 66529-9 66534-9 77606-2 788-0",
    "/min": "8867-4 9279-1",
    "10*3/uL": "6690-2 777-3",
    "10*6/uL": "26453-1 789-8",
    "Cel": "8310-5",
    "K/uL": "26464-8 26515-7",
    "U/L": "1742-6 1920-8 6768-6",
    "a": "DALY QALY",
    "cm": "33728-7 8302-2 9843-4",
    "fL": "21000-5 30428-7 32207-3 32623-1 787-2",
    "g/L": "10834-0",
    "g/dL": "1751-7 2885-2 718-7 786-4",
    "kU/L": "6075-6 6082-2 6085-5 6095-4 6106-9 6158-0 6189-5 6206-7 6246-3 6248-9 6273-7 6276-0 6833-8 6844-5 7258-7",
    "kg": "29463-7 74006-8",
    "kg/m2": "39156-5",
    "mL/min/{1.73_m2}": "33914-3",
    "m[IU]/L": "3016-3",
    "mg/dL": "17861-6 18262-6 19123-9 1975-2 20505-4 2085-9 2093-3 2160-0 2339-0 2345-7 2571-8 3094-0 38483-4 42719-5 49765-1 5792-7 5797-6 5804-0 6299-2",
    "mg/g": "14959-1",
    "mm": "33756-8",
    "mm[Hg]": "8462-4 8480-6",
    "mmol/L": "2028-9 20565-8 2069-3 2075-0 2823-3 2947-0 2951-2 33037-3 6298-4",
    "ng/dl": "3024-7",
    "ng/mL": "2857-1 57905-2",
    "pH": "5803-2",
    "pg": "785-6",
    "pg/mL": "33762-6 89579-7",
    "ug/L": "2276-4",
    "ug/dL": "2498-4 2500-7",
    "units": "71970-8 71972-4",
    "{#}": "85343-2 85344-0 85352-3",
    "{T-score}": "38265-5",
    "{count}": "46240-8",
    "{nominal}": "5811-5 75443-2 84215-3",
    "{score}": "72106-8 72514-3 QOLS",
}


def by_code(groups):
    lookup = {}
    for label, codes in groups.items():
        for code in codes.split():
            if code in lookup:
                raise ValueError("Conflicting normalization rules")
            lookup[code] = label
    return lookup


DRUGS = by_code(DRUG_CODES)
UNITS = by_code(LAB_CODES)
SINGLE_NAMES = sorted({name for product in DRUG_CODES for name in product.split(" + ")},
                      key=len, reverse=True)
INGREDIENT = re.compile(r"(?:" + "|".join(map(re.escape, SINGLE_NAMES)) + r")\b")
# A slash in a concentration (MG/ML, MG/HR, MG/ACTUAT) is not a drug boundary.
COMPONENTS = re.compile(r"\s*(?:\+|/(?!\s*(?:ml|hr|actuat)\b))\s*|\s+(?:and|with)\s+")


def description_ingredients(description):
    """Return only reviewed ingredient names, and only for a fully matched product."""
    label = " ".join(description.casefold().split())
    names = set()
    for part in COMPONENTS.split(label):
        part = re.sub(r"^\d+(?:\.\d+)?\s*(?:hr|ml|actuat)\s+", "", part)
        match = INGREDIENT.match(part)
        if not match:
            return None
        names.add(match.group())
    return names


def generic_name(code, description):
    """Quarantine a recognizable ingredient set that contradicts a reviewed code."""
    known = DRUGS.get(code)
    names = description_ingredients(description)
    if known:
        # Brand-only labels and blank descriptions still have a reviewed code.
        if names and names != set(known.split(" + ")):
            return None
        return known
    return " + ".join(sorted(names)) if names else None
