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
    """Une entrée = une sous-liste ; à défaut, on coupe à chaque segment réduit à un numéro."""
    if isinstance(x, list) and x and all(isinstance(y, list) for y in x):
        out = []
        for y in x:
            if y and all(isinstance(z, list) for z in y):
                out += entries(y)
            else:
                out.append(list(strings(y)))
        return out
    out, cur = [], []
    for s in strings(x):
        if re.fullmatch(r"\s*\d+\s*", re.sub(r"<[^>]+>", "", s)) and cur:
            out.append(cur)
            cur = []
        cur.append(s)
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

def parse(fields):
    raw = " ".join(fields)
    mb = re.search(r"<b>(.*?)</b>", raw, re.S)
    bold = clean(mb.group(1)) if mb else ""
    txt = clean(raw)
    m = REF.search(txt)
    if not m:
        return None
    daf = gem(m.group(2))
    side = "a" if m.group(3) == "." else "b"
    rest = txt[m.end():].strip(" /")
    en = ""
    if "\u272D" in rest:
        rest, en = rest.split("\u272D", 1)
    pre, old, after = rest, "", ""
    ml = re.search(r"[A-Za-z\u00C0-\u00FF]", rest)
    if ml:
        pre = rest[:ml.start()].strip(" /")
        k = ml.start()
        while k < len(rest) and not HEB.match(rest[k]):
            k += 1
        old = rest[ml.start():k].strip(" /,;")
        after = rest[k:].strip(" /")
    l, h = "", pre
    if bold and bold in pre:
        l = bold
        h = pre.replace(bold, "", 1).strip(" /")
    else:
        words = [w for w in re.split(r"[\s/]+", pre) if w]
        idx = [i for i, w in enumerate(words) if LAAZ.match(w)]
        if idx:
            h = " ".join(words[idx[0]:])
            l = " ".join(words[:idx[0]])
    if not h or not daf:
        return None
    return {"d": daf, "s": side, "h": h, "l": l, "o": old, "n": after[:400], "e": en.strip()[:400]}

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
