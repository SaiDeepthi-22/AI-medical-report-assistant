"""Plain-language descriptions of what common tests measure.

These are general educational statements about the test itself. They say nothing about the
user's own result and are always shown as "general information".
"""
GLOSSARY: dict[str, str] = {
    "hemoglobin": "A protein in red blood cells that carries oxygen around the body.",
    "wbc": "White blood cells, part of the immune system that helps the body respond to germs.",
    "rbc": "Red blood cells, which carry oxygen from the lungs to the rest of the body.",
    "platelets": "Small blood cell fragments that help blood to clot.",
    "glucose": "The amount of sugar (glucose) in the blood, the body's main energy source.",
    "fasting glucose": "Blood sugar measured after not eating for several hours.",
    "random glucose": "Blood sugar measured at any time of day, regardless of when you last ate.",
    "total cholesterol": "The overall amount of cholesterol, a fatty substance, in the blood.",
    "hdl": "HDL cholesterol, a lipoprotein that carries cholesterol in the blood; often called "
           "'good' cholesterol.",
    "ldl": "LDL cholesterol, a lipoprotein that carries cholesterol in the blood; often called "
           "'bad' cholesterol.",
    "triglycerides": "A type of fat found in the blood.",
    "creatinine": "A waste product from muscles that the kidneys filter out; used to look at "
                  "how well the kidneys are filtering.",
    "urea": "A waste product from protein breakdown that the kidneys remove from the blood.",
    "sodium": "An electrolyte that helps control fluid balance, nerves and muscles.",
    "potassium": "An electrolyte important for nerve signals and for heart and muscle function.",
    "tsh": "Thyroid-stimulating hormone, made by the pituitary gland to signal the thyroid.",
    "hba1c": "A measure of average blood sugar over roughly the previous two to three months.",
    "alt": "An enzyme found mainly in the liver; used in liver blood tests.",
    "ast": "An enzyme found in the liver and also in muscle and heart; used in liver blood tests.",
    "bilirubin": "A yellow pigment made when red blood cells break down; processed by the liver.",
    "vitamin d": "The level of vitamin D, which the body uses for bones and other functions.",
    "vitamin b12": "The level of vitamin B12, needed for nerves and for making red blood cells.",
    "hematocrit": "The percentage of blood volume made up of red blood cells.",
    "mcv": "The average size of red blood cells.",
    "esr": "How quickly red blood cells settle in a tube of blood; a general, non-specific "
           "marker used alongside other tests.",
    "crp": "A protein made by the liver that rises when there is inflammation in the body.",
    "uric acid": "A waste product formed from the breakdown of substances called purines.",
    "calcium": "A mineral needed for bones, nerves, muscles and the heart.",
}


def describe(key: str) -> str | None:
    return GLOSSARY.get(key)
