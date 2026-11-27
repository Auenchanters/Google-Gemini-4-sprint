window.SCENES = {
  "intro": {
    "shots": [
      { "dur": 7, "video": "cutscenes/media/city_intro.mp4", "clock": "00:10",
        "sub": [[0.6, "A city where it never stops raining."], [4.2, "One window on the ninth floor is still lit."]],
        "items": [{ "at": 5.4, "kind": "circle", "x": 960, "y": 520, "r": 90, "label": "9B" }] },
      { "dur": 6, "bg": "places/22_crime-scene-apartment", "push": [1, 1.06], "clock": "00:10",
        "sub": [[0.4, "Elias Crane, the landlord. Dead in his own flat."]],
        "items": [
          { "at": 0.7, "kind": "photo", "img": "characters/09_victim-chalk-outline", "x": 1080, "y": 110, "w": 760, "h": 570, "tag": "Scene · 9B", "sfx": "cut_hit/sub" },
          { "at": 2.0, "kind": "title", "text": "Elias Crane, 61", "x": 80, "y": 690 }] },
      { "dur": 8, "clock": "22:50",
        "sub": [[0.3, "His watch stopped at 22:50."], [4.0, "Someone wiped the knife. Someone forgot a glass."]],
        "items": [
          { "at": 0.3, "kind": "photo", "img": "evidence/34_stopped-wristwatch", "x": 100, "y": 150, "w": 540, "h": 540, "tag": "Watch · victim" },
          { "at": 1.5, "kind": "circle", "x": 370, "y": 420, "r": 170, "label": "22:50" },
          { "at": 4.0, "kind": "photo", "img": "evidence/29_bloody-knife", "x": 690, "y": 150, "w": 540, "h": 540, "tag": "Knife · kitchen" },
          { "at": 5.0, "kind": "photo", "img": "evidence/30_fingerprint-on-glass", "x": 1280, "y": 150, "w": 540, "h": 540, "tag": "Glass · 9B" }] },
      { "dur": 10, "clock": "21:30 – 00:10",
        "sub": [[0.3, "Three people were near him tonight."], [5.2, "Each one knows only part of what happened."]],
        "items": [
          { "at": 0.3, "kind": "photo", "img": "characters/51_suspect-state-calm", "x": 100, "y": 80, "w": 520, "h": 560, "tag": "Leon Marsh · night porter" },
          { "at": 1.0, "kind": "card", "text": "“I never left the desk.”", "x": 100, "y": 680, "w": 520 },
          { "at": 3.0, "kind": "photo", "img": "characters/05_suspect-nightclub-singer", "x": 700, "y": 80, "w": 520, "h": 560, "tag": "Vera Lune · singer" },
          { "at": 3.6, "kind": "card", "text": "“I was on stage all night.”", "x": 700, "y": 680, "w": 520 },
          { "at": 5.8, "kind": "photo", "img": "characters/07_suspect-corporate-lawyer", "x": 1300, "y": 80, "w": 520, "h": 560, "tag": "Ada Stroud · lawyer" },
          { "at": 6.4, "kind": "card", "text": "“I left at ten to ten.”", "x": 1300, "y": 680, "w": 520 }] },
      { "dur": 8, "bg": "ui/43_evidence-board", "dim": 0.75, "push": [1, 1.04],
        "sub": [[0.3, "Everyone here lies about something."], [3.8, "Pin two statements that cannot both be true."]],
        "items": [
          { "at": 0.4, "kind": "card", "text": "Porter: “I never left the desk.”", "x": 160, "y": 330, "w": 640 },
          { "at": 1.6, "kind": "card", "text": "Witness: “At 22:45 the desk was empty.”", "x": 1120, "y": 330, "w": 640 },
          { "at": 3.2, "kind": "link", "x1": 800, "y1": 400, "x2": 1120, "y2": 400 },
          { "at": 4.4, "kind": "badge", "x": 960, "y": 400 }] },
      { "dur": 6, "bg": "places/15_interrogation-room", "push": [1, 1.07],
        "sub": [[0.5, "Push until one of them breaks."]],
        "items": [{ "at": 1.2, "kind": "title", "text": "Ground Truth", "x": 80, "y": 640, "big": true, "sfx": "pro_sub_drop/soft" }],
        "sfx": [[5.0, "whoosh_big/thump_deep"]] }
    ]
  },
  "mid": {
    "shots": [
      { "dur": 6, "bg": "evidence/31_cctv-still", "push": [1, 1.06], "clock": "22:35",
        "sub": [[0.3, "22:35. Vera Lune was never at the club."]],
        "items": [
          { "at": 0.2, "kind": "tag", "text": "CCTV · lobby", "x": 80, "y": 70 },
          { "at": 1.4, "kind": "circle", "x": 960, "y": 560, "r": 210, "label": "Vera Lune" }] },
      { "dur": 7, "bg": "places/17_tenement-corridor-in-rain", "push": [1, 1.06], "clock": "22:45",
        "sub": [[0.3, "22:45. She crossed the lobby on her way to 7A."], [3.8, "The porter's desk was empty. Just the lamp."]],
        "items": [{ "at": 3.6, "kind": "card", "text": "“The desk was empty. Just the lamp.” — Vera Lune", "x": 80, "y": 600, "w": 980 }] },
      { "dur": 4, "clock": "22:40 – 23:05",
        "items": [{ "at": 0.3, "kind": "title", "text": "So where was the porter?", "x": 80, "y": 480 }],
        "sfx": [[1.8, "riser/dark"]] }
    ]
  },
  "win": {
    "shots": [
      { "dur": 6, "bg": "characters/53_suspect-state-broken", "fit": "contain", "push": [1, 1.05], "clock": "02:14",
        "sub": [[0.5, "“Alright. I went up there to talk to him.”"]],
        "items": [{ "at": 0.2, "kind": "tag", "text": "Interview · Leon Marsh", "x": 80, "y": 70 }] },
      { "dur": 8, "bg": "places/17_tenement-corridor-in-rain", "push": [1, 1.06], "clock": "22:40 – 22:55",
        "sub": [[0.3, "22:40. He left the desk with the master keys."], [4.2, "22:50. Elias threatened to report the thefts."]],
        "items": [
          { "at": 0.6, "kind": "card", "text": "22:40 · leaves the desk", "x": 80, "y": 560, "w": 620 },
          { "at": 4.4, "kind": "card", "text": "22:50 · apartment 9B", "x": 80, "y": 680, "w": 620 }] },
      { "dur": 9, "clock": "22:50",
        "sub": [[0.3, "The watch. The glass. The keys on the stairs."], [5.0, "Every piece points to one man."]],
        "items": [
          { "at": 0.3, "kind": "photo", "img": "evidence/34_stopped-wristwatch", "x": 100, "y": 90, "w": 460, "h": 460, "tag": "Watch · 22:50" },
          { "at": 1.1, "kind": "photo", "img": "evidence/30_fingerprint-on-glass", "x": 730, "y": 90, "w": 460, "h": 460, "tag": "Glass · staff print" },
          { "at": 1.9, "kind": "photo", "img": "evidence/40_ring-of-keys", "x": 1360, "y": 90, "w": 460, "h": 460, "tag": "Keys · stair landing" },
          { "at": 3.0, "kind": "link", "x1": 330, "y1": 550, "x2": 900, "y2": 720 },
          { "at": 3.1, "kind": "link", "x1": 960, "y1": 550, "x2": 960, "y2": 720 },
          { "at": 3.2, "kind": "link", "x1": 1590, "y1": 550, "x2": 1020, "y2": 720 },
          { "at": 3.6, "kind": "card", "text": "Leon Marsh, night porter", "x": 660, "y": 720, "w": 600 },
          { "at": 4.4, "kind": "badge", "x": 330, "y": 550 },
          { "at": 4.56, "kind": "badge", "x": 960, "y": 550 },
          { "at": 4.72, "kind": "badge", "x": 1590, "y": 550 }] },
      { "dur": 6, "video": "cutscenes/media/city_outro.mp4",
        "sub": [[0.5, "The rain kept falling. The case was closed."]],
        "items": [{ "at": 1.6, "kind": "title", "text": "Case closed", "x": 80, "y": 640, "big": true, "sfx": "pro_sub_drop/soft" }] }
    ]
  },
  "loss": {
    "shots": [
      { "dur": 6, "bg": "characters/12_detective-walking-to-skyline", "fit": "contain", "push": [1, 1.05], "clock": "03:00 – 06:00",
        "sub": [[0.4, "No confession. No case."]] },
      { "dur": 5, "bg": "characters/51_suspect-state-calm", "fit": "contain", "push": [1, 1.05], "clock": "06:00",
        "sub": [[0.3, "By morning the porter is back at his desk."]],
        "items": [{ "at": 0.2, "kind": "tag", "text": "Front desk · 06:00", "x": 80, "y": 70 }] },
      { "dur": 5, "video": "cutscenes/media/city_outro.mp4",
        "items": [{ "at": 1.0, "kind": "title", "text": "Case gone cold", "x": 80, "y": 640, "big": true, "sfx": "pro_sub_drop/low" }] }
    ]
  }
}
