#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""llms-full.txt — AI axtarış/cavab sistemləri üçün saytın TAM mətni (markdown-ayrılmış, təmiz URL-lərlə).

Mənbə: build.py-dakı EXAMS (imtahan formatı), tools/kb_data.json (DB snapshot: nişanlar, cütlər, mövzular),
bloq-*.html yazılarının mətni. Rəqəmlərin hamısı bu mənbələrdəndir; əl ilə yazılmış rəqəm yoxdur.
Nümunə sual mətni BURAYA qoyulmur (yalnız mövzu adları və say) — sual bankı tətbiqdədir.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

R = Path(__file__).resolve().parent.parent
SITE = "https://kecdim.az"
DATA = R / "tools" / "kb_data.json"


def _kb() -> dict:
    return json.loads(DATA.read_text(encoding="utf-8")) if DATA.exists() else {"signs": [], "pairs": [], "topics": []}


def counts() -> dict:
    d = _kb()
    groups = {s["category_slug"] for s in d["signs"]}
    seen = {frozenset((p["sign_a"], p["sign_b"])) for p in d["pairs"]}
    return {"signs": len(d["signs"]), "groups": len(groups), "pairs": len(seen),
            "topics": sum(1 for t in d["topics"] if len(t["samples"]) >= 3)}


def _post_text(f: Path) -> tuple[str, str, str]:
    s = f.read_text(encoding="utf-8")
    t = re.search(r"<title>(.*?)</title>", s, re.S)
    title = re.sub(r"\s*\|\s*Keçdim\s*$", "", html.unescape(t.group(1).strip())) if t else f.stem
    dm = re.search(r'"datePublished":"([\d-]+)"', s)
    m = re.search(r"<h1.*?(?=<!-- FOOTER)", s, re.S)
    body = m.group(0) if m else ""
    body = re.sub(r'<div style="background:radial-gradient.*?</div>\s*</div>', "", body, flags=re.S)   # CTA qutusu
    body = re.sub(r"<h1[^>]*>(.*?)</h1>", "", body, flags=re.S)
    body = re.sub(r"<h[23][^>]*>(.*?)</h[23]>", lambda x: "\n\n## " + re.sub(r"<[^>]+>", "", x.group(1)) + "\n", body, flags=re.S)
    body = re.sub(r"<br\s*/?>|</p>|</div>|</li>|</tr>", "\n", body)
    body = re.sub(r"<[^>]+>", "", body)
    body = html.unescape(body)
    body = re.sub(r"[ \t]+\n", "\n", body)
    body = re.sub(r"\n{3,}", "\n\n", body).strip()
    body = re.sub(r"^.*(Tətbiqi yüklə|Keçdim-i yüklə).*$", "", body, flags=re.M)
    return title, (dm.group(1) if dm else ""), re.sub(r"\n{3,}", "\n\n", body).strip()


def write(exams: list[dict], questions_label: str, plans: str, apple: str, play: str) -> int:
    d = _kb()
    c = counts()
    out = [f"""# Keçdim — tam mətn

> Keçdim — Azərbaycanda imtahanlara hazırlıq tətbiqi (iOS və Android, Azərbaycan dili). Real formatda sınaq imtahanları,
> izahlı suallar, səhvlərin təkrarı. Müstəqil hazırlıq tətbiqidir — DİM, DYP və dövlət qurumları ilə rəsmi əlaqəsi yoxdur.
> Sual bazası: {questions_label} sual. Məhsul sahibi: PROTECH SOLUTIONS GROUP, MMC (Protech), Bakı. Sayt: {SITE}

Qısa xəritə: {SITE}/llms.txt · Sitemap: {SITE}/sitemap.xml
Yükləmə: App Store {apple} · Google Play {play}

## Qiymət

- Pulsuz: tətbiq qeydiyyatsız işləyir, gündəlik pulsuz sual limiti, səhvlərin təkrarı həmişə pulsuz, offline həll.
- Keçdim+ (saytda bank kartı ilə, birdəfəlik, avtomatik yenilənmir): {plans}.
- Keçdim+ tətbiqdə: App Store / Google Play — avtomatik yenilənən abunə və ya imtahana qədər birdəfəlik paket (1 / 3 / 6 ay, sürücülük üçün ayrıca 30 gün; avtomatik yenilənmir); qiymət mağazada göstərilir.
- «Keçmədim»: real imtahandan keçmədiyini tətbiqdə qeyd edən, əvvəl ödəmiş istifadəçiyə 14 gün ərzində 1 ay yarı qiymətə (180 gündə bir dəfə).
"""]
    out.append("\n# İmtahanlar (tətbiqdəki sınaq formatı)\n")
    for e in exams:
        out.append(f"## {e['title']}\n{SITE}/imtahanlar/{e['slug']}\n\n{e['desc']}\n\nFormat: {'; '.join(e['fmt'])}.\n{e['rule']}\n")
        out.append("Bölmələr:\n" + "\n".join(f"- {n}: {cnt} sual" + (f" ({x})" if x else "") for n, cnt, x in e["sections"]))
        if e.get("bank"):
            out.append(f"\nSual bankı: {e['bank']}+ sual" + (f" — {e['bank_note']}" if e.get("bank_note") else ""))
        out.append("")
    # nişanlar
    groups: dict[str, dict] = {}
    for s in d["signs"]:
        groups.setdefault(s["category_slug"], {"title": s["category_title"], "items": []})["items"].append(s)
    out.append(f"\n# Yol nişanları kataloqu ({c['signs']} nişan, {c['groups']} qrup)\n{SITE}/yol-nisanlari\n")
    for g in groups.values():
        out.append(f"## {g['title']} ({len(g['items'])})")
        for s in g["items"]:
            out.append(f"- {s['code']} — {s['title']}" + (f": {s['description']}" if s["description"] else ""))
        out.append("")
    by = {s["code"]: s for s in d["signs"]}
    seen, rows = set(), []
    for p in d["pairs"]:
        k = frozenset((p["sign_a"], p["sign_b"]))
        if k not in seen:
            seen.add(k)
            rows.append(p)
    out.append(f"\n# Qarışdırılan nişan cütləri ({len(rows)})\n{SITE}/nisan-ferqleri\n")
    for p in rows:
        a, b = by[p["sign_a"]], by[p["sign_b"]]
        out.append(f"- {a['code']} ({a['title']}) və {b['code']} ({b['title']}): {p['diff_text']}")
    # mövzular
    out.append(f"\n\n# İmtahan mövzuları ({c['topics']})\n{SITE}/movzular\n")
    ex_title = {e["slug"]: e["title"] for e in exams}
    cur = None
    for t in sorted([t for t in d["topics"] if len(t["samples"]) >= 3], key=lambda t: (ex_title.get(t["exam_slug"], ""), -t["n"])):
        if t["exam_slug"] != cur:
            cur = t["exam_slug"]
            out.append(f"\n## {ex_title.get(cur, cur)}")
        out.append(f"- {t['title']} ({t['n']} sual): {SITE}/movzular/{t['exam_slug']}/{t['slug']}")
    # bloq
    out.append("\n\n# Bloq yazıları\n")
    n = 0
    for f in sorted(R.glob("bloq-*.html")):
        title, date, body = _post_text(f)
        out.append(f"\n## {title}\n{SITE}/{f.stem}" + (f" · {date}" if date else "") + f"\n\n{body}\n")
        n += 1
    (R / "llms-full.txt").write_text("\n".join(out).strip() + "\n", encoding="utf-8")
    return n
