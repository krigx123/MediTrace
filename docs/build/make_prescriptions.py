"""Sample prescriptions for testing MediTrace OCR (fictional clinic and doctor, marked as samples).

    python docs/build/make_prescriptions.py docs/samples/prescriptions
"""
import os
import random
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
LIB = "/usr/share/fonts/truetype/liberation/LiberationSans-{}.ttf"
SERIF = "/usr/share/fonts/truetype/liberation/LiberationSerif-{}.ttf"
f = lambda p, s, w="Regular": ImageFont.truetype(p.format(w), s)

RX = {
    "prescription_fever_allergy": {
        "date": "07/12/2026", "patient": "Ramesh K.", "age": "42 / M",
        "dx": "Viral fever, allergic rhinitis, mild dehydration",
        "meds": [("Paracip 500", "Paracetamol 500 mg", "1 tablet", "1-0-1", "5 days"),
                 ("Cetirin 10", "Cetirizine 10 mg", "1 tablet", "0-0-1", "5 days"),
                 ("ORS-Plus", "Oral Rehydration Salts", "1 sachet", "after each loose stool", "3 days")],
    },
    "prescription_diabetes_asthma": {
        "date": "07/12/2026", "patient": "Lakshmi S.", "age": "58 / F",
        "dx": "Type 2 diabetes, asthma, chest infection",
        "meds": [("Glucomet 500", "Metformin 500 mg", "1 tablet", "1-0-1 after food", "30 days"),
                 ("Salbu Inhaler", "Salbutamol 100 mcg", "2 puffs", "when breathless", "30 days"),
                 ("Amoxil-S 500", "Amoxicillin 500 mg", "1 capsule", "1-1-1", "5 days"),
                 ("Vitacal D3", "Calcium + Vitamin D3", "1 tablet", "0-1-0", "30 days")],
    },
}


def draw(rx):
    W, H = 1654, 2339  # A4 at 200 dpi
    im = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(im)
    blue = (20, 60, 130)
    d.rectangle([0, 0, W, 230], fill=(232, 240, 252))
    d.text((90, 50), "Sunshine Family Clinic", font=f(SERIF, 64, "Bold"), fill=blue)
    d.text((90, 135), "Dr. Meera Iyer, MBBS, MD (General Medicine)   Reg. No. KMC-000000", font=f(LIB, 30), fill=(40, 40, 40))
    d.text((90, 178), "12, 4th Cross, Jayanagar, Bengaluru 560041   Ph: 080-0000 0000", font=f(LIB, 28), fill=(70, 70, 70))
    d.line([(90, 250), (W - 90, 250)], fill=blue, width=4)
    y = 290
    for k, v in (("Patient", rx["patient"]), ("Age / Sex", rx["age"]), ("Date", rx["date"]), ("Diagnosis", rx["dx"])):
        d.text((90, y), f"{k}:", font=f(LIB, 34, "Bold"), fill="black")
        d.text((330, y), v, font=f(LIB, 34), fill="black")
        y += 62
    y += 30
    d.text((90, y), "Rx", font=f(SERIF, 90, "Bold"), fill=blue)
    y += 140
    for i, (brand, generic, dose, freq, dur) in enumerate(rx["meds"], 1):
        d.text((110, y), f"{i}.  {brand}", font=f(LIB, 46, "Bold"), fill="black")
        d.text((180, y + 62), f"{generic}", font=f(LIB, 34), fill=(50, 50, 50))
        d.text((180, y + 110), f"{dose}   {freq}   x {dur}", font=f(LIB, 34), fill=(50, 50, 50))
        y += 200
    y += 40
    d.text((90, y), "Advice: plenty of fluids, rest. Review after one week.", font=f(LIB, 34), fill="black")
    d.text((W - 520, H - 330), "Dr. Meera Iyer", font=f(SERIF, 44, "Italic"), fill=blue)
    d.line([(W - 560, H - 260), (W - 120, H - 260)], fill="black", width=2)
    d.text((W - 500, H - 245), "Signature", font=f(LIB, 28), fill=(70, 70, 70))
    d.text((90, H - 110), "SAMPLE PRESCRIPTION - FOR MEDITRACE OCR TESTING ONLY - NOT VALID", font=f(LIB, 28, "Bold"), fill=(190, 30, 30))
    return im


def as_photo(im, seed=7):
    """Phone-photo look: smaller, slightly rotated, warm paper, a little blur."""
    random.seed(seed)
    im = im.resize((im.width * 6 // 10, im.height * 6 // 10))
    paper = Image.new("RGB", im.size, (246, 240, 226))
    im = Image.blend(im, paper, 0.18)
    im = im.rotate(2.2, expand=True, fillcolor=(120, 110, 100))
    return im.filter(ImageFilter.GaussianBlur(0.8))


for name, rx in RX.items():
    im = draw(rx)
    im.save(os.path.join(OUT, name + ".png"), optimize=True)
as_photo(draw(RX["prescription_fever_allergy"])).save(os.path.join(OUT, "prescription_fever_allergy_photo.jpg"), quality=85)
print("done")
