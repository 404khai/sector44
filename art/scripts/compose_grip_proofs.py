"""Compose the CAPY-64 grip proof sheets: each rendered close-up beside its researched reference.

    python3 art/scripts/compose_grip_proofs.py

Writes the annotated PNGs into renders/CAPY-64/.
"""
import os
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = os.path.join(ROOT, "renders", "CAPY-64")
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def fnt(path, size):
    return ImageFont.truetype(path, size)


def fit(im, w, h):
    im = im.convert("RGB")
    s = min(w / im.width, h / im.height)
    out = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)
    canvas = Image.new("RGB", (w, h), (18, 20, 24))
    canvas.paste(out, ((w - out.width) // 2, (h - out.height) // 2))
    return canvas


def text_card(text, w, h):
    im = Image.new("RGB", (w, h), (245, 240, 225))
    d = ImageDraw.Draw(im)
    y = 22
    font = fnt(FONT, 17)
    bold = fnt(BOLD, 19)
    for line in text.split("\n"):
        if not line.strip():
            y += 12
            continue
        f = bold if line.startswith("--") else font
        for chunk in wrap(d, line, f, w - 44):
            d.text((22, y), chunk, fill=(25, 24, 22), font=f)
            y += 25
    return im


def wrap(d, line, font, width):
    words = line.split()
    out, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if d.textlength(trial, font=font) <= width:
            cur = trial
        else:
            if cur:
                out.append(cur)
            cur = w
    if cur:
        out.append(cur)
    return out or [""]


def sheet(path, title, subtitle, panels, cols=None):
    cols = cols or len(panels)
    rows = (len(panels) + cols - 1) // cols
    PW, PH = 560, 520
    cell_w, cell_h = PW + 36, PH + 150
    W = cols * cell_w + 36
    H = 120 + rows * cell_h + 40
    im = Image.new("RGB", (W, H), (13, 15, 19))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 92], fill=(24, 58, 78))
    d.text((28, 18), title, fill=(245, 248, 250), font=fnt(BOLD, 28))
    d.text((28, 58), subtitle, fill=(190, 214, 224), font=fnt(FONT, 15))
    for i, p in enumerate(panels):
        r, c = divmod(i, cols)
        x = 18 + c * cell_w
        y = 108 + r * cell_h
        src = p["img"]
        if isinstance(src, str) and src.lower().endswith(".txt"):
            pic = text_card(open(src).read(), PW, PH)
        else:
            pic = fit(Image.open(src), PW, PH)
        im.paste(pic, (x, y))
        d.rectangle([x - 1, y - 1, x + PW + 1, y + PH + 1], outline=(90, 110, 125), width=2)
        d.text((x + 4, y + PH + 10), p["label"], fill=(255, 214, 102), font=fnt(BOLD, 17))
        yy = y + PH + 36
        for line in p.get("lines", []):
            d.text((x + 4, yy), line, fill=(215, 221, 226), font=fnt(FONT, 14))
            yy += 20
    im.save(path, optimize=True)
    print("wrote", path)


def main():
    # ---- Sentinel: right hand on the hilt ------------------------------------
    sheet(
        os.path.join(BASE, "sentinel-hilt-grip-sheet.png"),
        "Sentinel — right hand on the hilt (weapon gate: hands <= 2 mm, fingers <= 1 mm)",
        "Reference: docs/animation-references/sword-grip.md + Fiore guards plate (S2-S4) · renders from the catalogue",
        [
            {"img": os.path.join(ROOT, "docs/animation-references/images/sword-grip/fiore-guards-plate.jpg"),
             "label": "Reference — Fiore dei Liberi, guards",
             "lines": ["sword-grip.md: the fist sits below the wing guard,",
                       "the hilt crosses the heel->web diagonal of the palm."]},
            {"img": os.path.join(BASE, "sentinel_raw/Sentinel_Combat_Idle_hand_45_00.png"),
             "label": "Sentinel_Combat_Idle f0 — Pflug guard",
             "lines": ["right hand on Grip: 0.0 mm; left on Grip_Support: 0.0 mm",
                       "grip_solve.grasp wraps all four fingers + thumb."]},
            {"img": os.path.join(BASE, "sentinel_raw/Sentinel_Crouch_Combat_F_hand_45_00.png"),
             "label": "Sentinel_Crouch_Combat_F f0 — open item closed",
             "lines": ["crouch family now copies the guard's grip flags;",
                       "little fingertip was 9 mm into the hilt -> 0.0 mm."]},
        ],
        cols=3,
    )

    # ---- Warden: aim and reload ---------------------------------------------
    def crop(name, box=(560, 190, 1130, 700)):
        im = Image.open(os.path.join(BASE, "warden_raw", name))
        p = os.path.join(BASE, "warden_raw", "_crop_" + name)
        im.crop(box).save(p)
        return p

    sheet(
        os.path.join(BASE, "warden-aim-reload-sheet.png"),
        "WARDEN — hands solved on Grip / Grip_Support / Mag_Socket (gate: both hands <= 2 mm)",
        "Reference: docs/animation-references/weapon-hold.md §§1-4 (shoulder pocket, cheek weld, firing and support hand)",
        [
            {"img": os.path.join(ROOT, "docs/animation-references/images/weapon-hold/rifle-stock-shoulder-cheek-weld.jpg"),
             "label": "Reference — rifle shoulder pocket / cheek weld",
             "lines": ["weapon-hold.md: butt in the pocket, support hand",
                       "forward on the handguard, wrist straight on the grip."]},
            {"img": crop("gunner_aim.png"),
             "label": "Gunner Aim_Idle — heavy gun",
             "lines": ["right hand on Grip 0.0 mm; support hand on",
                       "Grip_Support 0.0 mm; fingers wrapped via grasp()."]},
            {"img": crop("scout_aim_close.png"),
             "label": "SCOUT Aim_Idle — rifle",
             "lines": ["Grip_Support marker at 0.26 m; feasibility slide",
                       "pulls the gun in until both wrists reach."]},
            {"img": crop("gunner_reload_0.22_close.png"),
             "label": "Gunner Reload — mag out (t=0.22)",
             "lines": ["support hand follows Mag_Socket; magazine",
                       "rides the left hand (smoke: mag leaves the well)."]},
        ],
        cols=4,
    )

    # ---- Neuromancer: dagger grip --------------------------------------------
    ref = os.path.join(BASE, "dagger-ref.txt")
    with open(ref, "w") as fh:
        fh.write("--Reference: FM 3-25.150 Combatives, 7-3 (D1)\n"
                 "\"The best way to hold the knife is either with the straight grip or the reverse grip.\"\n\n"
                 "--Straight grip\n"
                 "Grip the knife in the strong hand by forming a 'vee' ... The handle should lay diagonally across the palm. Point the blade toward the enemy, usually with the cutting edge down.\n\n"
                 "--Reverse grip\n"
                 "Grip the knife with the blade held parallel with the forearm, cutting edge facing outward.\n\n"
                 "--> docs/animation-references/dagger-grip.md\n"
                 "The same grip_solve.hilt_in_hand heel->web contract as the sword; Dagger_SECTION (0.017, 0.021).\n"
                 "Carry clips align the blade line to the solved forearm (0.0 deg).\n"
                 "Gate on 25 dagger clips: hand <= 2 mm, finger <= 2 mm, guard/wrist 0.0 mm.")
    sheet(
        os.path.join(BASE, "neuromancer-dagger-grip-sheet.png"),
        "Neuromancer — dagger grip (straight/reverse handle contract; gate: hand <= 2 mm, guard clear)",
        "Reference: docs/animation-references/dagger-grip.md (D1 FM 3-25.150 §7-3, D2 SWAT knife grips, D3 MCCS-BLAK-2069)",
        [
            {"img": ref, "label": "Reference — straight & reverse grips",
             "lines": ["blade leaves the index side; handle across the palm."]},
            {"img": os.path.join(BASE, "dagger_raw/Neuromancer_Dagger_Idle_hand45_00.png"),
             "label": "Dagger_Idle — straight guard",
             "lines": ["right hand on Grip 0.0 mm; fingers wrapped."]},
            {"img": os.path.join(BASE, "dagger_raw/Neuromancer_Dagger_Draw_hand45_10.png"),
             "label": "Dagger_Draw f10 — blade clears the hip",
             "lines": ["the hand follows the Grip marker, not the other way."]},
            {"img": os.path.join(BASE, "dagger_raw/Neuromancer_Dagger_Slash_hand45_09.png"),
             "label": "Dagger_Slash f9 — cut",
             "lines": ["blade line authored from the hilt frame."]},
            {"img": os.path.join(BASE, "dagger_raw/Neuromancer_Dagger_Stab_hand45_09.png"),
             "label": "Dagger_Stab f9 — thrust",
             "lines": ["guard clear of the wrist (0.0 mm)."]},
            {"img": os.path.join(BASE, "dagger_raw/Neuromancer_Dagger_Block_hand45_00.png"),
             "label": "Dagger_Block f0 — guard up",
             "lines": ["guard ring clear of wrist and forearm."]},
            {"img": os.path.join(BASE, "dagger_raw/Neuromancer_Dagger_Stow_Hip_hand45_13.png"),
             "label": "Dagger_Stow_Hip f13 — sheathed",
             "lines": ["grip marker remains at the scabbard throat;",
                       "DaggerHand transform rebuilt from dagger_grip()."]},
        ],
        cols=4,
    )


if __name__ == "__main__":
    main()
