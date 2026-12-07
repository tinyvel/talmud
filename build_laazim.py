#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_laazim.py : fabrique les fichiers de la'azim de Rachi pour l'appli Talmud.

Source : Moshe Catane, « Otzar La'azei Rashi » (partie Talmud), publié par Sefaria.
Résultat : un fichier laazim/<Traité>.json par traité, chargé à la demande par l'appli.

Usage :
  python3 build_laazim.py --probe Berakhot   # écrit laazim/probe.txt (contrôle du format, rien d'autre)
  python3 build_laazim.py                    # tous les traités
  python3 build_laazim.py Berakhot Shabbat   # seulement ceux-là
"""
import html, json, os, re, sys, time, urllib.parse, urllib.request

TRACTATES = ["Berakhot","Shabbat","Eruvin","Pesachim","Rosh Hashanah","Yoma","Sukkah","Beitzah","Taanit","Megillah","Moed Katan","Chagigah","Yevamot","Ketubot","Nedarim","Nazir","Sotah","Gittin","Kiddushin","Bava Kamma","Bava Metzia","Bava Batra","Sanhedrin","Makkot","Shevuot","Avodah Zarah","Horayot","Zevachim","Menachot","Chullin","Bekhorot","Arakhin","Temurah","Keritot","Meilah","Niddah"]
API = "https://www.sefaria.org/api/texts/"
OUT = "laazim"
HEB = re.compile(r"[\u0590-\u05FF]")
REF = re.compile(r"\(\s*([^()]*?)\s*([\u05D0-\u05EA\"\u05F4\u05F3']{1,6})\s*([.:])\s*\)")
LAAZ = re.compile(r"^[\u05D0-\u05EA]+[\"\u05F4][\u05D0-\u05EA]+$")

def fetch(book):
    ref = ("Otzar La'azei Rashi, Talmud, " + book).replace(" ", "_")
    url = API + urllib.parse.quote(ref, safe="_,'") + "?context=0&commentary=0&pad=0&wrapLinks=0"
    req = urllib.request.Request(url, headers={"User-Agent": "talmud-pwa-build/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)

def strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, list):
        for y in x:
            yield from strings(y)

def entries(x):
    """Sefaria donne une liste de textes : un texte = une entrée complète « n° / (réf) / ... »."""
    segs = [t for t in strings(x)]
    if segs and sum(1 for t in segs if REF.search(clean(t))) >= len(segs) // 2:
        return [[t] for t in segs if REF.search(clean(t))]
    out, cur = [], []
    for t in segs:
        if re.fullmatch(r"\s*\d+\s*", clean(t)) and cur:
            out.append(cur)
            cur = []
        cur.append(t)
    if cur:
        out.append(cur)
    return out

def clean(s):
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()

def gem(letters):
    v = {}
    for i, c in enumerate("אבגדהוזחט"): v[c] = i + 1
    for i, c in enumerate("יכלמנסעפצ"): v[c] = (i + 1) * 10
    for i, c in enumerate("קרשת"): v[c] = (i + 1) * 100
    v.update({"ך": 20, "ם": 40, "ן": 50, "ף": 80, "ץ": 90})
    return sum(v.get(c, 0) for c in letters)

def first(tag, s):
    m = re.search(r"<%s[^>]*>(.*?)</%s>" % (tag, tag), s, re.S)
    return clean(m.group(1)) if m else ""

def parse(fields):
    """Entrée type : « 1 / (ברכות ד.) / <b>mot commenté</b><br>לעז / vieux français / <b>sens</b><br><small>note</small><br><span>✭ English</span> »"""
    raw = " ".join(fields)
    parts = [p.strip() for p in raw.split(" / ")]
    if len(parts) < 4:
        return None
    m = REF.search(clean(parts[1]))
    if not m:
        return None
    daf = gem(m.group(2))
    side = "a" if m.group(3) == "." else "b"
    # indice du champ « sens » : le premier, à partir du 4e, qui commence par <b>
    k = next((i for i in range(3, len(parts)) if parts[i].startswith("<b>")), None)
    if k is None:
        return None
    head = parts[2]
    commented = first("b", head)
    after_br = re.split(r"<br\s*/?>", head, 1)
    laaz_txt = clean(after_br[1]) if len(after_br) > 1 else ""
    # le la'az s'arrête à la première lettre latine (certaines entrées collent le français dans le même champ)
    ml = re.search(r"[A-Za-z\u00C0-\u00FF]", laaz_txt)
    latin_in_head = ""
    if ml:
        latin_in_head = laaz_txt[ml.start():].strip(" ()[]")
        laaz_txt = laaz_txt[:ml.start()].strip(" (")
    latin = [clean(p) for p in parts[3:k] if clean(p)]
    old = latin[0] if latin else latin_in_head
    meaning = " / ".join(parts[k:])
    he_mean = first("b", meaning)
    note = first("small", meaning)
    en = ""
    me = re.search(r"\u272D(.*?)</span>", meaning, re.S)
    if me:
        en = clean(me.group(1))
    if not laaz_txt or not daf:
        return None
    return {"d": daf, "s": side, "h": laaz_txt, "l": commented, "o": old, "m": he_mean, "n": note[:300], "e": en[:300]}

def probe(book):
    d = fetch(book)
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "probe.txt"), "w", encoding="utf-8") as f:
        f.write("Clés de la réponse : %s\n" % sorted(d.keys()))
        for k in ("he", "text"):
            v = d.get(k)
            f.write("%s : type=%s, éléments=%s\n" % (k, type(v).__name__, len(v) if isinstance(v, list) else "-"))
        src = d.get("he") or d.get("text")
        es = entries(src)
        f.write("Entrées détectées : %d\n\n" % len(es))
        for e in es[:8]:
            f.write("BRUT   : %r\n" % (e,))
            f.write("ANALYSE: %s\n\n" % json.dumps(parse(e), ensure_ascii=False))
    print("laazim/probe.txt écrit")

def build(book):
    d = fetch(book)
    res = []
    for src in (d.get("he"), d.get("text")):
        if src:
            res = [p for p in (parse(e) for e in entries(src)) if p]
            if res:
                break
    os.makedirs(OUT, exist_ok=True)
    name = book.replace(" ", "_") + ".json"
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
        json.dump({"t": book, "src": "Moshe Catane, Otzar La'azei Rashi (via Sefaria)", "v": res}, f, ensure_ascii=False, separators=(",", ":"))
    print("%-15s %4d la'azim -> %s" % (book, len(res), name))

if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "--probe":
        probe(a[1] if len(a) > 1 else "Berakhot")
    else:
        for b in (a or TRACTATES):
            try:
                build(b)
            except Exception as e:
                print("%-15s ÉCHEC : %s" % (b, e))
            time.sleep(1)
