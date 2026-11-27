"""Write prompts.json: 50 round-1 concept assets in two styles, grayscale with rare neon accents."""

import json
from pathlib import Path

STYLES = {
    "S": (
        "Low-key, mostly black image. Stippled engraving illustration like dark fantasy book art: dense white ink stipple dots, "
        "fine cross-hatching and film grain on a pure black background, like a negative woodcut. "
        "Strict grayscale, film noir mood, one hard light source, deep shadows."
    ),
    "P": (
        "Low-key, dark image on a charcoal-black background. Hand-painted non-photorealistic "
        "illustration like a Blender Grease Pencil and EEVEE toon "
        "render: loose painterly brush texture, thick sketchy ink outlines, visible strokes, flat "
        "shading blocks. Fully desaturated dark grayscale palette, charcoal tones, film noir light."
    ),
}
NO_ACCENT = "No colour anywhere: everything is black, white and gray."
ACCENT = "The only colour in the whole image is a glowing neon {color} on {what}; everything else stays grayscale."
SETTING = "A rain-soaked modern city, timeless noir mood, not tied to any country."
SUSPECT_MAN = (
    "head-and-shoulders portrait of the same middle-aged man, receding hairline, thick "
    "moustache, crumpled white shirt with loosened collar, seated in an interrogation room under one bare bulb"
)
STATE_SEED = 4242
FRAME = "Full-bleed image, no border, no frame, no white margins."

# Extra things to avoid, by asset id.
EXTRA_NEG = {
    6: "lanterns, chinese characters, east asian",
    7: "western business suit",
    8: "american police, sheriff, police hat with badge, gun",
    20: "people, police officer, american",
    33: "text, numbers, barcode, letters",
    36: "pistol, semi-automatic, brass, gold",
    39: "orange filter, yellow filter, tan filter",
    40: "handcuffs",
    44: "red, tea, cup",
    47: "finger, hand",
    49: "person, face, blindfold",
}

# (style, aspect, name, subject, accent) — accent is None or (color, what).
ASSETS = [
    # Characters
    ("S", "3:4", "Detective, full figure", "a hard-boiled detective in a long trench coat and fedora under a single streetlamp in heavy rain, tenement balconies behind", None),
    ("P", "1:1", "Detective, portrait", "head-and-shoulders portrait of a tired detective in his forties, stubble, loosened tie, cigarette smoke curling", None),
    ("S", "3:4", "Suspect: landlord", "portrait of an older tenement landlord in a vest and rolled-up sleeves, heavy-lidded eyes, a ring of keys on his belt, suspicious half-smile", None),
    ("P", "3:4", "Suspect: startup founder", "portrait of a young tech startup founder in a hoodie, sleepless eyes, laptop glow on his face", None),
    ("S", "3:4", "Suspect: nightclub singer", "portrait of a glamorous nightclub singer in a sequined evening gown, holding a vintage microphone, guarded eyes", None),
    ("P", "3:4", "Witness: street vendor", "a wiry street-food vendor at a roadside coffee cart at night, dented kettle on a small stove, paper cups, steam rising, watching the street", None),
    ("S", "3:4", "Suspect: corporate lawyer", "portrait of a sharp woman defence lawyer in a dark tailored suit, hair in a tight bun, clutching case files, cold stare", None),
    ("P", "3:4", "Constable sidekick", "a burly veteran police sergeant with a thick moustache in a plain dark uniform and peaked cap, holding a nightstick and a small notebook, rain on his shoulders", None),
    ("S", "4:3", "Victim chalk outline", "top-down view of a dark tiled floor with a white chalk outline of a person drawn on it, like a crime-scene diagram, a dark stain on the tiles near the outline, a few scattered papers", ("red", "the stain")),
    ("S", "3:4", "Hooded figure on rooftop", "a hooded figure in a long coat standing on a city rooftop between water towers, seen from behind", None),
    ("P", "16:9", "Suspect breaking: 3 states", "character expression sheet of one middle-aged man, three head portraits side by side, each different: left calm and smug with a slight smirk; middle anxious, sweating, eyes darting sideways; right broken, weeping with his face crumpling", None),
    ("S", "3:4", "Detective walking to skyline", "a modern-day detective in a trench coat and fedora, hands in his pockets, seen from behind walking down the middle of a wet empty avenue toward a wall of glass skyscrapers, coat flaring in the wind; he carries no weapon, there is no castle, no sword, no cloak, no hood", None),
    ("S", "4:3", "Police commissioner", "a stern police commissioner behind a heavy desk, ceiling fan, cigarette smoke, files piled high", None),
    ("P", "3:4", "Forensics analyst", "a forensics analyst in gloves shining a UV torch on a glass table, revealing a fingerprint", ("blue", "the fingerprint and the torch beam")),
    # Environments
    ("S", "16:9", "Interrogation room", "a bare interrogation room: one hanging bulb, metal table, two chairs, a one-way mirror", None),
    ("P", "16:9", "Interrogation room, painted", "a bare interrogation room from the detective's chair: hanging bulb, metal table, empty chair opposite", None),
    ("S", "16:9", "Tenement corridor in rain", "a long open-air tenement corridor at night in heavy rain, laundry lines, dim doorways", None),
    ("P", "16:9", "Startup office at 3 a.m.", "a tech startup office at 3 a.m., rows of glowing monitors, bean bags, one desk lamp on", None),
    ("S", "16:9", "Rainy street with taxis", "a rain-soaked city street at night with old boxy taxis, puddle reflections", None),
    ("S", "16:9", "Holding cell", "an empty police lock-up cell, iron bars throwing long shadows across a concrete floor, a bare concrete bench, a single small barred window with moonlight, no people", None),
    ("P", "16:9", "Records room", "a cramped police records room, towering stacks of bound files, a single green-shaded lamp", None),
    ("S", "16:9", "Crime scene apartment", "a ransacked small apartment, overturned chair, blood spattered across the wall", ("red", "the blood spatter")),
    ("S", "16:9", "Rooftop water tanks", "city rooftops at night crowded with water towers and antennas, distant towers in mist", None),
    ("P", "16:9", "Local train platform", "a deserted elevated train platform at midnight, black sky, thick fog, a train arriving with one bright headlight cutting through the dark", None),
    ("P", "16:9", "Detective's office, blinds", "a detective's office at night, light through window blinds striping the wall and desk", None),
    ("S", "16:9", "Nightclub interior", "a smoky 1970s-style jazz nightclub, empty stage, a single spotlight, round tables", None),
    ("S", "16:9", "Alley with evidence marker", "a narrow wet alley at night, in the foreground a large glowing evidence marker tent standing on the wet ground, reflected in a puddle", ("blue", "the evidence marker tent and its reflection")),
    ("S", "16:9", "Title screen skyline", "a vast city skyline under a full moon, seen from a hill, tiny figure in a coat in the foreground", None),
    # Evidence and props
    ("S", "1:1", "Bloody knife", "a kitchen knife lying on a floor, blood on the blade", ("red", "the blood")),
    ("P", "1:1", "Fingerprint on glass", "a drinking glass with a fingerprint on it, close-up", ("blue", "the fingerprint")),
    ("S", "4:3", "CCTV still", "a grainy high-angle CCTV still of a figure in a coat at a building gate at night", None),
    ("P", "1:1", "Cracked phone", "a smartphone with a shattered screen lying face up on wet tarmac", None),
    ("S", "1:1", "Torn train ticket", "a torn plain cardboard train ticket stub with a single punched hole, beside a crumpled blank paper slip, on a dark wooden table, all paper is blank", None),
    ("S", "1:1", "Stopped wristwatch", "a broken wristwatch with cracked glass, hands stopped", None),
    ("P", "1:1", "Nightclub matchbook", "an open matchbook lying on a dark wooden bar counter, two matches torn out, one burnt match beside it, black background", None),
    ("S", "1:1", "Revolver", "an old six-shot revolver with a round cylinder and wooden grip lying on a desk, beside a few spent cartridge cases", None),
    ("P", "4:3", "Case file", "an open police case file folder with photos paper-clipped inside, coffee ring stain", None),
    ("S", "1:1", "Evidence bag", "a sealed plastic evidence bag holding a torn piece of cloth stained with blood", ("red", "the bloodstain")),
    ("P", "1:1", "Lipstick cigarette", "a stubbed-out cigarette in a heavy glass ashtray, the cigarette paper and filter are white, a vivid lipstick print on the filter", ("red", "the lipstick print")),
    ("S", "1:1", "Ring of keys", "a large iron key ring holding six old skeleton keys, lying on a stone floor", None),
    ("P", "1:1", "Polaroid", "a polaroid photo of a smiling man, a corner burned away", None),
    ("S", "1:1", "Crumpled note", "a crumpled handwritten note half flattened on a table, ink smudged", None),
    # UI and motifs
    ("P", "16:9", "Evidence board", "close-up of a corkboard filling the entire frame, mugshot photos, newspaper clippings and handwritten notes pinned in a web, connected by taut string between pins", ("red", "the string")),
    ("S", "1:1", "Icon: good cop", "a round emblem showing an open palm raised in a calm, reassuring gesture, centered, simple silhouette", None),
    ("S", "1:1", "Icon: bad cop", "a round emblem showing a clenched fist coming down hard onto a tabletop, cracks and a coffee cup jumping from the impact, side view, centered, bold simple silhouette", None),
    ("S", "1:1", "Icon: bluff", "a round emblem showing a playing card held face down, centered, simple silhouette", None),
    ("S", "1:1", "Icon: silence", "a round emblem showing closed lips sealed shut with a zipper, centered, simple silhouette", None),
    ("P", "16:9", "Stress meter motif", "a cracked pane of glass with a heartbeat line running across it", ("red", "the heartbeat line")),
    ("S", "1:1", "Badge emblem", "a metal police badge shaped like a shield, lying flat, an engraved open eye at its center, the badge object only, no person, no lettering", None),
    ("S", "3:4", "Confession splash", "a suspect slumped over an interrogation table, head in hands, under one harsh bulb", None),    # Asset 11 split into three portraits of one man, sharing a seed for a consistent face
    ("P", "3:4", "Suspect state: calm", f"{SUSPECT_MAN}, calm and smug, a slight smirk, relaxed eyes, arms crossed", None),
    ("P", "3:4", "Suspect state: nervous", f"{SUSPECT_MAN}, anxious, beads of sweat on his forehead, eyes darting sideways, lips pressed tight", None),
    ("P", "3:4", "Suspect state: broken", f"{SUSPECT_MAN}, broken down, weeping, face crumpling, one hand pressed to his forehead", None),
]


def main() -> None:
    items = []
    for n, (style, aspect, name, subject, accent) in enumerate(ASSETS, start=1):
        colour = ACCENT.format(color=accent[0], what=accent[1]) if accent else NO_ACCENT
        prompt = (
            f"{STYLES[style]} Subject: {subject}. {SETTING} {colour} {FRAME} "
            "No text, no lettering, no logos, no watermark."
        )
        item = {"id": n, "name": name, "style": style, "aspect": aspect, "prompt": prompt}
        if n >= 51:
            item["seed"] = STATE_SEED
        if n in EXTRA_NEG:
            item["neg"] = EXTRA_NEG[n]
        items.append(item)
    assert len(items) == 53, len(items)
    Path(__file__).with_name("prompts.json").write_text(json.dumps(items, indent=1), encoding="utf-8")
    print(f"wrote {len(items)} prompts")


if __name__ == "__main__":
    main()
