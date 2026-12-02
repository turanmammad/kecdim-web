#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Bilik bazası səhifələri (Faza 2) — `tools/kb_data.json` (canlı DB snapshot, tools/kb_fetch.py) → statik HTML.

Yaradılan səhifələr (hamısı təmiz URL, `cleanUrls:true`):
  /yol-nisanlari            kataloq: 130 nişan, 6 qrup, şəkillərlə (ItemList)
  /yol-nisanlari/<kod>      YALNIZ təsviri (description) olan nişanlar üçün (kod: «3.27» → «3-27»);
                            nazik məzmun qapısı: unikal söz < 60 → `noindex,follow` + sitemap-dan xaric
  /nisan-ferqleri           aktiv nişan cütləri (sign_pairs, status=active)
  /movzular                 mövzu bələdçiləri indeksi
  /movzular/<imtahan>/<mövzu>   ≥25 aktiv sualı olan mövzular; 3–4 izahlı nümunə; qalanı «tətbiqdə» CTA
  404.html                  xüsusi 404 (noindex)

🔴 Qaydalar: rəqəm yalnız JSON-dan (DB); ARTİ/autogen/üçüncü tərəf sualları kb_fetch.py-da süzülür; nişan şəkilləri
Supabase Storage-da qalır (böyüdülmür — mənbə 50 px-dir, bulanıq olmasın deyə native ölçüdə göstərilir);
heç bir qanun maddəsi nömrəsi uydurulmur.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

import seo

R = seo.R
SITE = seo.SITE
DATA = R / "tools" / "kb_data.json"
E = lambda s: html.escape(str(s), quote=True)

GROUP_ORDER = ["xeberdarliq", "ustunluk", "qadaga", "mecburi", "melumatverici", "servis"]
THIN_WORDS = 60        # nişan səhifəsi: unikal söz həddi (audit §4.8)
TOPIC_MIN_WORDS = 150  # mövzu səhifəsi: həddi (audit §4.8)

KB_CSS = """
.kb-hero{padding:48px 0 18px}.kb-hero h1{font-size:clamp(30px,4vw,46px);line-height:1.1;margin:10px 0 14px}
.kb-hero .lead{color:var(--mut);font-size:18px;max-width:760px;margin:0}
.kb-crumb{font:500 14px Inter;color:var(--mut)}.kb-crumb a{color:var(--cta);text-decoration:underline;text-underline-offset:3px}
.kb-sec{padding:22px 0}.kb-sec h2{font-size:26px;margin-bottom:12px}.kb-sec h3{font-size:19px;margin:0 0 8px}
.kb-note{color:var(--mut);font-size:15px;margin-top:12px}
.kb-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:12px;margin:14px 0 0;padding:0;list-style:none}
.kb-tile{display:flex;gap:12px;align-items:center;background:#fff;border:1px solid var(--line);border-radius:14px;padding:10px 12px;min-height:72px}
a.kb-tile:hover{border-color:var(--g)}
.kb-img{flex:none;width:64px;height:64px;display:flex;align-items:center;justify-content:center;background:#F6F8F5;border-radius:10px}
.kb-img img{max-width:50px;max-height:54px;width:auto;height:auto}
.kb-tile b{font:700 15px Manrope;display:block}.kb-tile span{font:500 13.5px/1.35 Inter;color:var(--mut);display:block}
.kb-pair{background:#fff;border:1px solid var(--line);border-radius:16px;padding:16px 18px;margin:12px 0}
.kb-pair .row{display:flex;flex-wrap:wrap;gap:14px;align-items:center}.kb-pair .vs{font:800 14px Manrope;color:var(--mut)}
.kb-pair p{margin:12px 0 0}
.kb-q{background:#fff;border:1px solid var(--line);border-radius:16px;padding:18px 20px;margin:14px 0}
.kb-q ol{margin:10px 0;padding-left:0;list-style:none}.kb-q li{padding:8px 12px;border:1px solid var(--line);border-radius:10px;margin:6px 0;font:500 15.5px/1.45 Inter}
.kb-q li.ok{border-color:var(--cta);background:var(--tint)}.kb-q .why{margin:10px 0 0;color:#2E3834}
.kb-list{display:flex;flex-wrap:wrap;gap:8px;padding:0;list-style:none;margin:10px 0}
.kb-list a{display:inline-block;font:600 14px Inter;padding:8px 14px;border-radius:999px;background:#fff;border:1px solid var(--line)}
.kb-list a:hover{border-color:var(--g)}
.kb-cols{display:grid;grid-template-columns:1fr auto;gap:28px;align-items:start}.kb-art{background:#F6F8F5;border-radius:14px;padding:18px;display:flex;align-items:center;justify-content:center;min-width:120px}
.kb-art img{width:auto;height:auto;max-width:100%}
@media(max-width:700px){.kb-cols{grid-template-columns:1fr}.kb-art{order:-1}}
"""


def load() -> dict:
    return json.loads(DATA.read_text(encoding="utf-8"))


def natural(code: str):
    """«1.10» «1.2»-dən sonra gəlsin (DB sort_order eyni/leksikoqrafikdir)."""
    return tuple(int(x) if x.isdigit() else 0 for x in code.split("."))


def code_slug(code: str) -> str:
    return code.replace(".", "-")


def wc(*parts: str) -> int:
    return len(re.sub(r"<[^>]+>", " ", " ".join(parts)).split())


def _head(shell: dict, *, path: str, title: str, descr: str, ld: dict, robots: str | None = None) -> str:
    url = SITE + path
    rb = f'<meta name="robots" content="{robots}">\n' if robots else ""
    return f"""<!DOCTYPE html>
<html lang="az">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)}</title>
<meta name="description" content="{E(descr)}">
{rb}<link rel="canonical" href="{url}">
<meta name="theme-color" content="#15803D">
<link rel="icon" href="/favicon.svg" type="image/svg+xml"><link rel="icon" href="/favicon-32.png" sizes="32x32" type="image/png"><link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta property="og:type" content="website"><meta property="og:site_name" content="Keçdim"><meta property="og:locale" content="az_AZ">
<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(descr)}">
<meta property="og:url" content="{url}"><meta property="og:image" content="{SITE}/og-image.png">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{SITE}/og-image.png">
<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@700;800&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
{seo.jsonld(ld)}
<style>{shell['css']}{shell['exam_css']}{KB_CSS}</style>
{shell['ga']}</head>
"""


def _page(shell: dict, *, path: str, title: str, descr: str, ld: dict, main: str, robots: str | None = None,
          cta: bool = True) -> str:
    head = _head(shell, path=path, title=title, descr=descr, ld=ld, robots=robots)
    tail = (f"<!-- CTA -->{shell['cta']}" if cta else "") + f"<!-- FOOTER -->\n{shell['foot']}\n</body>\n</html>\n"
    return shell["resolve"](head + "<body>\n" + shell["nav"] + "\n<main>" + main + "</main>\n" + tail)


def _crumb(items: list[tuple[str, str]]) -> str:
    out = []
    for i, (n, u) in enumerate(items):
        out.append(f'<span aria-current="page">{E(n)}</span>' if i == len(items) - 1
                   else f'<a href="{u.replace(SITE, "") or "/"}">{E(n)}</a>')
    return '<nav class="kb-crumb" aria-label="Breadcrumb">' + " › ".join(out) + "</nav>"


def _graph(path: str, page_type: str, title: str, descr: str, crumbs: list[tuple[str, str]], extra: list[dict] | None = None,
           page_extra: dict | None = None) -> dict:
    url = SITE + path
    node = {"@type": page_type, "@id": url, "url": url, "name": title, "description": descr, "inLanguage": "az",
            "isPartOf": {"@id": seo.WEBSITE_ID}, "publisher": {"@id": seo.ORG_ID}}
    node.update(page_extra or {})
    return {"@context": "https://schema.org",
            "@graph": [node, seo.breadcrumb_node(crumbs)] + (extra or []) + [seo.org_node(), seo.website_node()]}


def _img(s: dict, lazy: bool = True) -> str:
    alt = E(f"{s['code']} {s['title']} yol nişanı")
    return (f'<img src="{E(s["image_url"])}" alt="{alt}" width="{s["w"]}" height="{s["h"]}" decoding="async"'
            + (' loading="lazy"' if lazy else "") + ">")


def _stores(shell: dict, camp: str) -> str:
    return shell["stores"].replace("site_hero", camp)


# ─────────────────────────────── yol nişanları ───────────────────────────────
def build_signs(shell: dict, d: dict) -> list[Path]:
    signs, pairs = sorted(d["signs"], key=lambda s: natural(s["code"])), d["pairs"]
    by_code = {s["code"]: s for s in signs}
    groups = {}
    for s in signs:
        groups.setdefault(s["category_slug"], {"title": s["category_title"], "first": s["sort_order"], "items": []})
        groups[s["category_slug"]]["items"].append(s)
    order = [g for g in GROUP_ORDER if g in groups] + [g for g in groups if g not in GROUP_ORDER]
    page_codes = {s["code"] for s in signs if s["description"]}      # YALNIZ təsviri olanlar
    sign_topic = next((t for t in d["topics"] if t["title"] == "Yol nişanları" and t["exam_slug"] == "surucululuk-dyp"), None)

    out_dir = R / "yol-nisanlari"
    out_dir.mkdir(exist_ok=True)
    written = []

    # --- kataloq ---
    n_signs, n_groups = len(signs), len(order)
    n_desc = len(page_codes)
    title = f"Yol nişanları: {n_signs} nişan, {n_groups} qrup, şəkillərlə | Keçdim"
    descr = (f"Yol nişanları kataloqu: {n_groups} qrupda {n_signs} nişan, şəkilləri və adları ilə. Xəbərdarlıq, üstünlük, qadağa, "
             f"məcburi, məlumatverici və servis nişanları; DYP imtahanına hazırlıq üçün.")
    toc = "".join(f'<li><a href="#qrup-{g}">{E(groups[g]["title"])} ({len(groups[g]["items"])})</a></li>' for g in order)
    secs = []
    for g in order:
        tiles = []
        for s in groups[g]["items"]:
            has = s["code"] in page_codes
            inner = (f'<span class="kb-img">{_img(s)}</span><span><b>{E(s["code"])}</b><span>{E(s["title"])}</span></span>')
            tiles.append((f'<li id="n-{code_slug(s["code"])}"><a class="kb-tile" href="/yol-nisanlari/{code_slug(s["code"])}">{inner}</a></li>')
                         if has else f'<li id="n-{code_slug(s["code"])}"><div class="kb-tile">{inner}</div></li>')
        secs.append(f'<section class="kb-sec" id="qrup-{g}"><div class="wrap"><h2>{E(groups[g]["title"])}</h2>'
                    f'<p class="kb-note">{len(groups[g]["items"])} nişan</p><ul class="kb-grid">{"".join(tiles)}</ul></div></section>')
    bank = (f" Tətbiqdə «Yol nişanları» mövzusunda {sign_topic['n']} aktiv sual var." if sign_topic else "")
    crumbs = [("Keçdim", SITE + "/"), ("Yol nişanları", SITE + "/yol-nisanlari")]
    items_ld = {"@type": "ItemList", "name": "Yol nişanları", "numberOfItems": n_signs, "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": f"{s['code']} {s['title']}", "image": s["image_url"],
         **({"url": f"{SITE}/yol-nisanlari/{code_slug(s['code'])}"} if s["code"] in page_codes else {})}
        for i, s in enumerate(signs)]}
    main = f"""<section class="kb-hero"><div class="wrap">{_crumb(crumbs)}
<h1>Yol nişanları: {n_signs} nişan, {n_groups} qrup</h1>
<p class="lead">Aşağıda yol nişanlarının qrupları, kodları və adları şəkillərlə verilib. Sürücülük (DYP) imtahanında nişanları tanımaq və qarışdırılan nişanları ayırd etmək tələb olunur.{E(bank)} Qarışan cütləri ayrıca səhifədə müqayisə et: <a href="/nisan-ferqleri" style="color:var(--cta);font-weight:600;text-decoration:underline">nişan fərqləri</a>.</p>
<ul class="kb-list">{toc}</ul>
<p class="kb-note">Şəkillər Keçdim tətbiqinin nişan kataloqundandır; {n_desc} nişanın ayrıca izah səhifəsi var. Rəsmi mənbə — Yol hərəkəti haqqında Azərbaycan Respublikası Qanunu və DYP; Keçdim müstəqil hazırlıq tətbiqidir.</p>
</div></section>
{"".join(secs)}"""
    ld = _graph("/yol-nisanlari", "CollectionPage", title, descr, crumbs, extra=[items_ld])
    f = R / "yol-nisanlari.html"
    f.write_text(_page(shell, path="/yol-nisanlari", title=title, descr=descr, ld=ld, main=main), encoding="utf-8")
    written.append(f)

    # --- fərdi nişan səhifələri (yalnız təsviri olanlar) ---
    report = []
    for s in signs:
        if s["code"] not in page_codes:
            continue
        code, slug = s["code"], code_slug(s["code"])
        path = f"/yol-nisanlari/{slug}"
        grp = groups[s["category_slug"]]
        mine = [p for p in pairs if code in (p["sign_a"], p["sign_b"])]
        pair_html, pair_text = [], []
        for p in mine:
            o = by_code[p["sign_b"] if p["sign_a"] == code else p["sign_a"]]
            link = (f'<a href="/yol-nisanlari/{code_slug(o["code"])}" style="color:var(--cta);font-weight:700;text-decoration:underline">{E(o["code"])} — {E(o["title"])}</a>'
                    if o["code"] in page_codes else f'<b>{E(o["code"])} — {E(o["title"])}</b>')
            pair_html.append(f'<div class="kb-pair"><div class="row"><span class="kb-img">{_img(s, False)}</span><span class="vs">vs</span>'
                             f'<span class="kb-img">{_img(o)}</span><span>{link}</span></div><p>{E(p["diff_text"])}</p></div>')
            pair_text.append(f'{o["title"]} {o["description"]} {p["diff_text"]}')
        faq = [(f"{code} nişanı nə bildirir?", s["description"])]
        if mine:
            faq.append((f"{code} nişanı hansı nişanlarla qarışdırılır?",
                        " ".join(p["diff_text"] for p in mine)))
        # unikal söz sayı: izah + cütlər (+ cüt tərəfdaşının adı/izahı) — qrup adı, naviqasiya, CTA, disklaymer SAYILMIR
        uniq = wc(s["description"], *pair_text)
        index = uniq >= THIN_WORDS
        sibs = grp["items"]
        i = sibs.index(s)
        nav = []
        for lab, o in (("‹ Əvvəlki", sibs[i - 1] if i > 0 else None), ("Sonrakı ›", sibs[i + 1] if i + 1 < len(sibs) else None)):
            if o:
                href = f'/yol-nisanlari/{code_slug(o["code"])}' if o["code"] in page_codes else f'/yol-nisanlari#n-{code_slug(o["code"])}'
                nav.append(f'<a href="{href}">{lab}: {E(o["code"])} {E(o["title"])}</a>')
        t = f"{code} «{s['title']}» yol nişanı: mənası | Keçdim"
        dsc = f"{code} «{s['title']}» nişanı: {s['description']} Qarışdırılan nişanlar və DYP imtahanına hazırlıq — Keçdim."
        crumbs = [("Keçdim", SITE + "/"), ("Yol nişanları", SITE + "/yol-nisanlari"), (f"{code} {s['title']}", SITE + path)]
        faq_ld = {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                                                     for q, a in faq]}
        main = f"""<section class="kb-hero"><div class="wrap">{_crumb(crumbs)}
<div class="kb-cols"><div><h1>{E(code)} — {E(s['title'])}</h1>
<p class="lead">{E(s['description'])}</p>
<p class="kb-note">Qrup: <a href="/yol-nisanlari#qrup-{E(s['category_slug'])}" style="color:var(--cta);font-weight:600;text-decoration:underline">{E(s['category_title'])}</a> ({len(sibs)} nişan).</p></div>
<div class="kb-art">{_img(s, False)}</div></div></div></section>
{('<section class="kb-sec"><div class="wrap"><h2>Qarışdırılan nişanlar</h2>' + "".join(pair_html) + '</div></section>') if pair_html else ''}
<section class="kb-sec"><div class="wrap"><h2>Tez-tez verilən suallar</h2>
{"".join(f'<h3>{E(q)}</h3><p>{E(a)}</p>' for q, a in faq)}
<p class="kb-note">Bu səhifədəki izah Keçdim nişan kataloqundandır; qanun maddəsi nömrəsi göstərilmir. Dəqiq qüvvə dairəsi və istisnalar üçün rəsmi mənbəyə (Yol hərəkəti haqqında Azərbaycan Respublikası Qanunu, DYP) bax.</p>
</div></section>
<section class="kb-sec"><div class="wrap"><h2>İmtahanda yoxla</h2>
<p>DYP imtahanında nişanları məna ilə tanımaq lazımdır. Tətbiqdə nişan sualları izahla verilir; səhv etdiklərin təkrar siyahısına düşür.</p>
<div class="stores" style="display:flex;flex-wrap:wrap;gap:12px;margin:16px 0">{_stores(shell, "site_sign_" + slug.replace("-", "_"))}</div>
<ul class="kb-list">{"".join(f"<li>{a}</li>" for a in nav)}<li><a href="/yol-nisanlari">Bütün nişanlar</a></li><li><a href="/nisan-ferqleri">Nişan fərqləri</a></li><li><a href="/imtahanlar/surucululuk-dyp">DYP imtahanı</a></li></ul>
</div></section>"""
        ld = _graph(path, "WebPage", t, dsc, crumbs, extra=[faq_ld],
                    page_extra={"primaryImageOfPage": {"@type": "ImageObject", "url": s["image_url"], "width": s["w"], "height": s["h"]}})
        f = out_dir / f"{slug}.html"
        f.write_text(_page(shell, path=path, title=t, descr=dsc, ld=ld, main=main,
                           robots=None if index else "noindex,follow"), encoding="utf-8")
        written.append(f)
        report.append((code, uniq, index))
    (R / "tools" / "kb_signs_report.json").write_text(json.dumps(report), encoding="utf-8")
    return written


# ─────────────────────────────── nişan fərqləri ───────────────────────────────
def build_pairs(shell: dict, d: dict) -> list[Path]:
    signs = {s["code"]: s for s in d["signs"]}
    page_codes = {s["code"] for s in d["signs"] if s["description"]}
    seen, rows = set(), []
    for p in d["pairs"]:                                       # A-B və B-A bir cütdür (audit §4.8-5)
        key = frozenset((p["sign_a"], p["sign_b"]))
        if key in seen:
            continue
        seen.add(key)
        rows.append(p)
    sort_of = lambda p: (min(natural(p["sign_a"]), natural(p["sign_b"])), p["id"])
    rows.sort(key=sort_of)

    def tag(s):
        t = f'<b>{E(s["code"])}</b> {E(s["title"])}'
        return (f'<a href="/yol-nisanlari/{code_slug(s["code"])}" style="color:var(--cta);text-decoration:underline">{t}</a>'
                if s["code"] in page_codes else t)

    cards = []
    for p in rows:
        a, b = signs[p["sign_a"]], signs[p["sign_b"]]
        cards.append(f'<div class="kb-pair" id="f-{code_slug(a["code"])}-{code_slug(b["code"])}"><div class="row">'
                     f'<span class="kb-img">{_img(a)}</span><span>{tag(a)}</span><span class="vs">vs</span>'
                     f'<span class="kb-img">{_img(b)}</span><span>{tag(b)}</span></div><p>{E(p["diff_text"])}</p></div>')
    n = len(rows)
    title = f"Yol nişanlarının fərqləri: {n} qarışan cüt | Keçdim"
    descr = (f"İmtahanda ən çox qarışdırılan {n} yol nişanı cütü yan-yana: hər cüt üçün şəkil və qısa fərq izahı. "
             "Dayanmaq/durmaq, üstünlük və xəbərdarlıq nişanları.")
    crumbs = [("Keçdim", SITE + "/"), ("Yol nişanları", SITE + "/yol-nisanlari"), ("Nişan fərqləri", SITE + "/nisan-ferqleri")]
    ld = _graph("/nisan-ferqleri", "CollectionPage", title, descr, crumbs, extra=[
        {"@type": "ItemList", "name": "Qarışdırılan yol nişanı cütləri", "numberOfItems": n, "itemListElement": [
            {"@type": "ListItem", "position": i + 1,
             "name": f"{signs[p['sign_a']]['code']} və {signs[p['sign_b']]['code']}: {p['diff_text']}"} for i, p in enumerate(rows)]}])
    main = f"""<section class="kb-hero"><div class="wrap">{_crumb(crumbs)}
<h1>Yol nişanlarının fərqləri: {n} qarışan cüt</h1>
<p class="lead">Aşağıdakı cütlərdə nişanlar bir-birinə bənzəyir və imtahanda səhv seçimə səbəb olur. Hər cüt üçün şəkillər və fərq izahı verilib. Bütün nişanları qruplar üzrə <a href="/yol-nisanlari" style="color:var(--cta);font-weight:600;text-decoration:underline">kataloqda</a> gör.</p>
<p class="kb-note">Cütlər Keçdim-in sual statistikasında tez-tez səhv seçilən nişanlardan seçilib. Qanun maddəsi nömrələri bu səhifədə verilmir — dəqiq qayda üçün rəsmi mənbəyə bax.</p></div></section>
<section class="kb-sec"><div class="wrap">{"".join(cards)}
<div class="stores" style="display:flex;flex-wrap:wrap;gap:12px;margin:22px 0">{_stores(shell, "site_sign_pairs")}</div>
<p class="kb-note">Keçdim müstəqil hazırlıq tətbiqidir — DİM, DYP və dövlət qurumları ilə rəsmi əlaqəsi yoxdur.</p></div></section>"""
    f = R / "nisan-ferqleri.html"
    f.write_text(_page(shell, path="/nisan-ferqleri", title=title, descr=descr, ld=ld, main=main), encoding="utf-8")
    return [f]


# ─────────────────────────────── mövzular ───────────────────────────────
LAW_TOPICS = {"Konstitusiya", "Dövlət qulluğu haqqında qanun", "İnzibati hüquq", "Əmək Məcəlləsi (seçilmiş maddələr)",
              "Normativ hüquqi aktlar", "İnzibati xətalar (ümumi hissə)", "Etik davranış qaydaları",
              "Ötmə və dayanma", "Yolayrıcları", "Sürücünün vəzifələri və sənədləri",
              "İnzibati məsuliyyət: cərimə, bal, hüquq məhdudiyyəti"}


def topic_path(t: dict) -> str:
    return f"/movzular/{t['exam_slug']}/{t['slug']}"


def build_topics(shell: dict, d: dict, exams: list[dict]) -> list[Path]:
    exam_title = {e["slug"]: e["title"] for e in exams}
    topics = [t for t in d["topics"] if len(t["samples"]) >= 3]
    out = []
    by_exam = {}
    for t in topics:
        by_exam.setdefault(t["exam_slug"], []).append(t)
    for t in topics:
        path = topic_path(t)
        et = exam_title[t["exam_slug"]]
        others = [o for o in by_exam[t["exam_slug"]] if o is not t][:12]
        qhtml = []
        for k, q in enumerate(t["samples"], 1):
            lis = "".join(f'<li class="{"ok" if i == q["correct"] else ""}">{chr(65 + i)}) {E(o)}'
                          + (" — <b>düzgün cavab</b>" if i == q["correct"] else "") + "</li>" for i, o in enumerate(q["options"]))
            qhtml.append(f'<article class="kb-q"><h3>Sual {k}</h3><p><b>{E(q["body"])}</b></p><ol>{lis}</ol>'
                         f'<p class="why"><b>İzah:</b> {E(q["explanation"])}</p></article>')
        left = t["n"] - len(t["samples"])
        legal = ('<p class="kb-note">Bu mövzu qanunvericiliyə əsaslanır: izahlar ümumi məlumat məqsədlidir, hüquqi məsləhət deyil. '
                 'Dəqiq mətn və dəyişikliklər üçün rəsmi mənbəyə (e-qanun.az, DYP, DİM) bax.</p>') if t["title"] in LAW_TOPICS else ""
        ttl = f"{t['title']} — {et}: nümunə suallar və izahlar | Keçdim"
        dsc = (f"{et} imtahanı, «{t['title']}» mövzusu: Keçdim sual bankında {t['n']} aktiv sual; burada {len(t['samples'])} "
               f"izahlı nümunə. Qalanını tətbiqdə həll et.")
        crumbs = [("Keçdim", SITE + "/"), ("Mövzular", SITE + "/movzular"), (t["title"], SITE + path)]
        intro = (f'<p class="lead"><a href="/imtahanlar/{t["exam_slug"]}" style="color:var(--cta);font-weight:600;text-decoration:underline">{E(et)}</a> '
                 f'imtahanı hazırlığında «{E(t["title"])}» mövzusu{(" (" + E(t["subject"]) + ")") if t["subject"] and t["subject"] != t["title"] else ""} '
                 f'üzrə Keçdim sual bankında <b>{t["n"]}</b> aktiv sual var, onlardan <b>{t["n_expl"]}</b>-nin izahı yazılıb. '
                 f'Aşağıda {len(t["samples"])} nümunə sual izahı ilə verilib; qalan {left} sual tətbiqdədir.</p>')
        words = wc(intro, *qhtml)
        index = words >= TOPIC_MIN_WORDS
        main = f"""<section class="kb-hero"><div class="wrap">{_crumb(crumbs)}
<h1>{E(t['title'])}: nümunə suallar</h1>{intro}</div></section>
<section class="kb-sec"><div class="wrap"><h2>Nümunə suallar və izahlar</h2>{"".join(qhtml)}
<p class="kb-note">Bu suallar bankın kiçik hissəsidir ({len(t['samples'])} / {t['n']}). Tam mövzunu izahlarla, təkrar sistemi və sınaqla tətbiqdə həll et.</p>{legal}
<div class="stores" style="display:flex;flex-wrap:wrap;gap:12px;margin:18px 0">{_stores(shell, "site_topic_" + t["exam_slug"].replace("-", "_"))}</div></div></section>
<section class="kb-sec"><div class="wrap"><h2>Eyni imtahanın digər mövzuları</h2><ul class="kb-list">
{"".join(f'<li><a href="{topic_path(o)}">{E(o["title"])}</a></li>' for o in others)}
<li><a href="/imtahanlar/{t['exam_slug']}">{E(et)} — imtahanın quruluşu</a></li><li><a href="/movzular">Bütün mövzular</a></li></ul>
<p class="kb-note">Keçdim müstəqil hazırlıq tətbiqidir — DİM, DYP və dövlət qurumları ilə rəsmi əlaqəsi yoxdur.</p></div></section>"""
        ld = _graph(path, "WebPage", ttl, dsc, crumbs, page_extra={
            "about": {"@type": "Thing", "name": t["title"]},
            "isPartOf": {"@id": seo.WEBSITE_ID}, "inLanguage": "az",
            "mentions": {"@type": "WebPage", "url": f"{SITE}/imtahanlar/{t['exam_slug']}", "name": et}})
        d_ = R / "movzular" / t["exam_slug"]
        d_.mkdir(parents=True, exist_ok=True)
        f = d_ / f"{t['slug']}.html"
        f.write_text(_page(shell, path=path, title=ttl, descr=dsc, ld=ld, main=main,
                           robots=None if index else "noindex,follow"), encoding="utf-8")
        out.append(f)

    # indeks
    total_open = sum(len(t["samples"]) for t in topics)
    blocks = []
    order = [e["slug"] for e in exams if e["slug"] in by_exam]
    for slug in order:
        ts = sorted(by_exam[slug], key=lambda t: (-t["n"], t["title"]))
        lis = "".join(f'<li><a href="{topic_path(t)}">{E(t["title"])} · {t["n"]} sual</a></li>' for t in ts)
        blocks.append(f'<section class="kb-sec"><div class="wrap"><h2><a href="/imtahanlar/{slug}">{E(exam_title[slug])}</a></h2>'
                      f'<ul class="kb-list">{lis}</ul></div></section>')
    n_t = len(topics)
    title = f"İmtahan mövzuları: {n_t} mövzu, izahlı nümunə suallar | Keçdim"
    descr = (f"Sürücülük, Dövlət Qulluğu, MİQ, Magistratura və digər imtahanlar üzrə {n_t} mövzu bələdçisi: hər mövzuda izahlı nümunə suallar "
             "və tətbiqdə tam sual bankı.")
    crumbs = [("Keçdim", SITE + "/"), ("Mövzular", SITE + "/movzular")]
    ld = _graph("/movzular", "CollectionPage", title, descr, crumbs, extra=[
        {"@type": "ItemList", "name": "İmtahan mövzuları", "numberOfItems": n_t, "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": t["title"], "url": SITE + topic_path(t)} for i, t in enumerate(topics)]}])
    main = f"""<section class="kb-hero"><div class="wrap">{_crumb(crumbs)}
<h1>İmtahan mövzuları</h1>
<p class="lead">Keçdim sual bankında ən azı {d['min_topic_q']} sualı olan {n_t} mövzu. Hər mövzu səhifəsində izahlı nümunə suallar var; tam bank, sınaq və təkrar sistemi tətbiqdədir.</p></div></section>
{"".join(blocks)}"""
    f = R / "movzular.html"
    f.write_text(_page(shell, path="/movzular", title=title, descr=descr, ld=ld, main=main), encoding="utf-8")
    out.append(f)
    return out


# ─────────────────────────────── 404 ───────────────────────────────
def build_404(shell: dict) -> Path:
    title = "Səhifə tapılmadı | Keçdim"
    main = """<section class="kb-hero"><div class="wrap"><h1>Səhifə tapılmadı</h1>
<p class="lead">Axtardığın ünvan mövcud deyil və ya köçürülüb. Aşağıdakı bölmələrdən birinə keç.</p>
<ul class="kb-list"><li><a href="/">Ana səhifə</a></li><li><a href="/bloq">Bloq</a></li><li><a href="/yol-nisanlari">Yol nişanları</a></li>
<li><a href="/movzular">Mövzular</a></li><li><a href="/imtahanlar/surucululuk-dyp">Sürücülük · DYP</a></li><li><a href="/imtahanlar/dovlet-qulluqu">Dövlət Qulluğu</a></li>
<li><a href="/imtahanlar/miq">MİQ</a></li><li><a href="/support">Dəstək</a></li></ul></div></section>"""
    head = _head(shell, path="/404", title=title, descr="Keçdim: səhifə tapılmadı.",
                 ld={"@context": "https://schema.org", "@type": "WebPage", "name": title}, robots="noindex,follow")
    head = re.sub(r'<link rel="canonical"[^>]*>\n?', "", head)
    head = re.sub(r'<meta property="og:url"[^>]*>', "", head)
    out = shell["resolve"](head + "<body>\n" + shell["nav"] + "\n<main>" + main + "</main>\n<!-- FOOTER -->\n" + shell["foot"] + "\n</body>\n</html>\n")
    f = R / "404.html"
    f.write_text(out, encoding="utf-8")
    return f


def exam_links_html(exam_slug: str) -> str:
    """İmtahan səhifəsinə «Mövzu bələdçiləri» bloku (daxili linkləmə) — mövzu səhifəsi olan imtahanlar üçün."""
    if not DATA.exists():
        return ""
    d = load()
    ts = sorted([t for t in d["topics"] if t["exam_slug"] == exam_slug and len(t["samples"]) >= 3], key=lambda t: (-t["n"], t["title"]))
    extra = ""
    if exam_slug == "surucululuk-dyp":
        extra = ('<li><a href="/yol-nisanlari">Yol nişanları kataloqu</a></li>'
                 '<li><a href="/nisan-ferqleri">Qarışdırılan nişanların fərqləri</a></li>')
    if not ts and not extra:
        return ""
    lis = "".join(f'<li><a href="{topic_path(t)}">{E(t["title"])}</a></li>' for t in ts[:24]) + extra
    return (f'<section class="ex-sec"><div class="wrap"><h2>Mövzu bələdçiləri</h2>'
            f'<ul class="ex-others" style="list-style:none;padding:0;margin:0">{lis}</ul></div></section>')


def build_all(shell: dict, exams: list[dict]) -> dict:
    d = load()
    w = build_signs(shell, d) + build_pairs(shell, d) + build_topics(shell, d, exams) + [build_404(shell)]
    return {"files": len(w), "signs_pages": sum(1 for f in w if f.parent.name == "yol-nisanlari")}
