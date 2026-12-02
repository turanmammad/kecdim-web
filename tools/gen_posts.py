#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Bloq yazılarını HTML-ə çevirir (bloq-dyp-10-sehv.html şablonundan), bloq.html siyahısına əlavə edir.

İki mənbə (hər ikisi İDEMPOTENTDİR — təkrar işlədilsə ikiqat yazmır):
  1. tools/posts_data.py  — kodda yazılmış yazılar (POSTS)
  2. content/blog-new/*.md — markdown yazılar. Format:

        ---
        title: Yazının başlığı
        description: Meta təsvir (≤ 155 simvol)
        slug: dyp-nisan-qruplari          # URL: /bloq-<slug>
        date: 2026-12-05                  # ISO; səhifədə «5 dekabr 2026» kimi görünür
        updated: 2026-12-10               # (ixtiyari) dateModified
        category: SÜRÜCÜLÜK               # (ixtiyari; yoxdursa slug-dan təxmin olunur)
        sources:                          # (ixtiyari) «Mənbələr» bölməsi + Article citation
          - https://…                     #   str (URL), «Ad — URL» və ya {title: …, url: …}
        ---
        Markdown mətn (## başlıq, ### alt başlıq, siyahı, cədvəl, **qalın**, [link](url)).

URL-lər TƏMİZDİR (`/bloq-<slug>`, `.html` yox). JSON-LD/breadcrumb/şrift/kontrast `tools/seo.py`-dən keçir.
İşlətmə:  python3 tools/gen_posts.py && python3 build.py --post
"""
import datetime as dt
import html
import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import seo
from posts_data import POSTS

R = Path(__file__).resolve().parent.parent
SITE = "https://kecdim.az"
import os
MD_DIR = Path(os.environ["KD_MD_DIR"]) if os.environ.get("KD_MD_DIR") else R / "content" / "blog-new"
DATE_HUMAN = "20 oktyabr 2026"
DATE_ISO = "2026-10-20"
AZ_MONTH_NAMES = ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avqust", "sentyabr", "oktyabr", "noyabr", "dekabr"]
CAT_COLOR = {"SÜRÜCÜLÜK": "#15803D", "DÖVLƏT QULLUĞU": "#0F766E", "MİQ": "#4F46E5", "STRATEGİYA": "#A16207",
             "SERTİFİKASİYA": "#7C3AED", "BURAXILIŞ": "#BE185D", "MAGİSTRATURA": "#4D7C0F"}
H = lambda s: html.escape(str(s), quote=True)
tpl = (R / "bloq-dyp-10-sehv.html").read_text(encoding="utf-8")
MARK = "<!-- kd-gen:"


def human(d: dt.date) -> str:
    return f"{d.day} {AZ_MONTH_NAMES[d.month - 1]} {d.year}"


# ───────────────────────────── markdown ─────────────────────────────
def _inline(t: str) -> str:
    t = H(t)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"(?<![\w*])\*([^*\s][^*]*?)\*(?![\w*])", r"<i>\1</i>", t)
    t = re.sub(r"(?<![\w])_([^_\s][^_]*?)_(?![\w])", r"<i>\1</i>", t)

    def link(m):
        txt, url = m.group(1), html.unescape(m.group(2))
        ext = re.match(r"https?://(?!(?:www\.)?kecdim\.az)", url)
        url = seo.normalize_urls(f'href="{url}"')[6:-1] if not ext else url
        return (f'<a href="{H(url)}"' + (' target="_blank" rel="noopener noreferrer"' if ext else "")
                + f' style="color:#15803D;text-decoration:underline;text-underline-offset:3px">{txt}</a>')
    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, t)


P = 'font:400 16px/1.75 Inter;color:#3C453F'


def md_to_html(md: str) -> str:
    lines = md.replace("\r\n", "\n").split("\n")
    out, i, first_h2 = [], 0, True
    while i < len(lines):
        ln = lines[i]
        if not ln.strip():
            i += 1
            continue
        m = re.match(r"^(#{1,4})\s+(.*)$", ln)
        if m:
            lvl, txt = len(m.group(1)), m.group(2).strip()
            if lvl == 1:
                i += 1          # başlıq frontmatter-dən gəlir
                continue
            if lvl == 2:
                out.append(f'<h2 style="margin:0;font:800 22px Manrope,sans-serif;margin-top:{32 if first_h2 else 28}px">{_inline(txt)}</h2>')
                first_h2 = False
            else:
                out.append(f'<h3 style="margin:0;font:800 18px Manrope,sans-serif;margin-top:22px">{_inline(txt)}</h3>')
            i += 1
            continue
        if re.match(r"^\s*\|.*\|\s*$", ln) and i + 1 < len(lines) and re.match(r"^\s*\|?\s*:?-{2,}", lines[i + 1]):
            rows = []
            while i < len(lines) and re.match(r"^\s*\|.*\|\s*$", lines[i]):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            head, body = rows[0], [r for r in rows[2:]]
            th = "".join(f'<th style="text-align:left;padding:10px 12px;border-bottom:2px solid #E4E8E2;font:700 14px Inter">{_inline(c)}</th>' for c in head)
            tr = "".join("<tr>" + "".join(f'<td style="padding:10px 12px;border-bottom:1px solid #EEF0EC;font:400 15px/1.5 Inter">{_inline(c)}</td>' for c in r) + "</tr>" for r in body)
            out.append(f'<div style="overflow-x:auto;margin-top:16px"><table style="border-collapse:collapse;width:100%"><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>')
            continue
        if re.match(r"^\s*([-*+]|\d+[.)])\s+", ln):
            ordered = bool(re.match(r"^\s*\d+[.)]\s+", ln))
            items = []
            while i < len(lines) and re.match(r"^\s*([-*+]|\d+[.)])\s+", lines[i]):
                items.append(re.sub(r"^\s*([-*+]|\d+[.)])\s+", "", lines[i]))
                i += 1
            tag = "ol" if ordered else "ul"
            out.append(f'<{tag} style="margin:12px 0 0;padding-left:22px;{P}">' + "".join(f"<li style=\"margin-top:6px\">{_inline(x)}</li>" for x in items) + f"</{tag}>")
            continue
        if ln.lstrip().startswith(">"):
            q = []
            while i < len(lines) and lines[i].lstrip().startswith(">"):
                q.append(lines[i].lstrip()[1:].strip())
                i += 1
            out.append(f'<div style="background:#F6F8F5;border:1px solid #E2E8E1;border-radius:14px;padding:16px 20px;margin-top:18px;font:400 15px/1.7 Inter;color:#3C453F">{_inline(" ".join(q))}</div>')
            continue
        if re.match(r"^\s*(---+|\*\*\*+)\s*$", ln):
            i += 1
            continue
        para = [ln.strip()]
        i += 1
        while i < len(lines) and lines[i].strip() and not re.match(r"^(#{1,4}\s|\s*([-*+]|\d+[.)])\s+|\s*>|\s*\|)", lines[i]):
            para.append(lines[i].strip())
            i += 1
        out.append(f'<p style="margin:12px 0 0;{P}">{_inline(" ".join(para))}</p>')
    return "\n".join(out)


def parse_md(path: Path):
    raw = path.read_text(encoding="utf-8")
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", raw, re.S)
    if not m:
        raise ValueError(f"{path.name}: frontmatter yoxdur")
    fm_txt, body = m.groups()
    try:
        import yaml
        fm = yaml.safe_load(fm_txt) or {}
        if not isinstance(fm, dict):
            raise ValueError("frontmatter mapping deyil")
    except Exception:      # sərbəst format (məs. başlıqda «:» var) — sətir-sətir oxu
        fm, key = {}, None
        for ln in fm_txt.split("\n"):
            km = re.match(r"^([A-Za-z_]+):\s*(.*)$", ln)
            if km:
                key = km.group(1)
                fm[key] = km.group(2).strip().strip("\"'") if km.group(2).strip() else []
            elif key and ln.strip().startswith("-"):
                fm.setdefault(key, [])
                if not isinstance(fm[key], list):
                    fm[key] = [fm[key]]
                fm[key].append(ln.strip()[1:].strip().strip("\"'"))
    for k in ("title", "description", "slug", "date"):
        if not fm.get(k):
            raise ValueError(f"{path.name}: frontmatter '{k}' yoxdur")
    fm["date"] = dt.date.fromisoformat(str(fm["date"]))
    if fm.get("updated"):
        fm["updated"] = dt.date.fromisoformat(str(fm["updated"]))
    fm["slug"] = re.sub(r"^bloq-", "", str(fm["slug"]).strip().strip("/"))
    return fm, body


def guess_cat(slug: str, title: str) -> str:
    t = (slug + " " + title).lower()
    for keys, cat in ((("dyp", "surucu", "sürücü", "yol-nisan", "yol nişan", "taksi"), "SÜRÜCÜLÜK"),
                      (("dq-", "dovlet", "dövlət"), "DÖVLƏT QULLUĞU"), (("miq", "müəllim"), "MİQ"),
                      (("sertifik",), "SERTİFİKASİYA"), (("buraxilis", "buraxılış"), "BURAXILIŞ"),
                      (("magistr",), "MAGİSTRATURA")):
        if any(k in t for k in keys):
            return cat
    return "STRATEGİYA"


def sources_html(srcs) -> str:
    items = []
    for s in srcs or []:
        if isinstance(s, dict):
            title, url = s.get("title") or s.get("name") or s.get("url"), s.get("url")
        else:
            s = str(s).strip()
            m = re.match(r"^(.*?)\s+[—–-]\s+(https?://\S+)$", s) or re.match(r"^\[(.*?)\]\((https?://[^)]+)\)$", s)
            title, url = (m.group(1), m.group(2)) if m else (re.sub(r"^https?://(www\.)?", "", s).split("/")[0], s)
        if url and str(url).startswith("http"):
            items.append(f'<li style="margin-top:6px"><a href="{H(url)}" target="_blank" rel="noopener noreferrer" style="color:#15803D;text-decoration:underline;text-underline-offset:3px">{H(title)}</a></li>')
    if not items:
        return ""
    return ('<h2 style="margin:0;font:800 22px Manrope,sans-serif;margin-top:32px">Mənbələr</h2>'
            f'<ol style="margin:12px 0 0;padding-left:22px;{P}">' + "".join(items) + "</ol>")


def all_posts():
    out = []
    for p in POSTS:
        out.append(dict(kind="py", slug=p["slug"], cat=p["cat"], title=p["title"], desc=p["desc"], min=p["min"],
                        date=dt.date.fromisoformat(DATE_ISO), human=DATE_HUMAN, p=p))
    if MD_DIR.is_dir():
        for f in sorted(MD_DIR.glob("*.md")):
            try:
                fm, body = parse_md(f)
            except Exception as ex:   # bir yazının pozuntusu qalanını dayandırmasın
                print(f"⚠️  {f.name}: {ex}")
                continue
            words = len(re.sub(r"[#*_`>|\[\]()-]", " ", body).split())
            cat = (fm.get("category") or guess_cat(fm["slug"], fm["title"])).upper().replace("İ", "İ")
            out.append(dict(kind="md", slug=fm["slug"], cat=cat, title=str(fm["title"]).strip(), desc=str(fm["description"]).strip(),
                            min=max(2, math.ceil(words / 200)), date=fm["date"], human=human(fm["date"]), fm=fm, body=body,
                            updated=fm.get("updated")))
    return out


# ───────────────────────────── şablon ─────────────────────────────
def article_body(x):
    col = CAT_COLOR.get(x["cat"], "#15803D")
    upd = f'<span>·</span><span>Yeniləndi: {human(x["updated"])}</span>' if x.get("updated") else ""
    parts = [f'<span style="font:600 12px Inter;color:{col};letter-spacing:.5px">{H(x["cat"])}</span>',
             f'<h1 style="margin:0;font:800 34px/1.25 Manrope,sans-serif;margin-top:14px;letter-spacing:-.5px;text-wrap:pretty">{H(x["title"])}</h1>',
             f'<div style="display:flex;align-items:center;gap:12px;margin-top:18px;font:500 13px Inter;color:#5B6661;flex-wrap:wrap"><span style="width:34px;height:34px;border-radius:50%;background:rgba(22,163,74,.12);display:flex;align-items:center;justify-content:center;font:800 14px Manrope,sans-serif;color:#15803D">K</span><span>Keçdim redaksiyası</span><span>·</span><span>{x["min"]} dəq oxu</span><span>·</span><span>{x["human"]}</span>{upd}</div>']
    if x["kind"] == "py":
        p = x["p"]
        parts.append(f'<div style="{P};margin-top:28px">{p["intro"]}</div>')
        for i, (h, t) in enumerate(p["secs"]):
            parts.append(f'<h2 style="margin:0;font:800 22px Manrope,sans-serif;margin-top:{32 if i == 0 else 28}px">{h}</h2>')
            parts.append(f'<div style="{P};margin-top:12px">{t}</div>')
        parts.append(f'<div style="background:rgba(22,163,74,.07);border-left:3px solid #16A34A;border-radius:0 14px 14px 0;padding:18px 22px;margin-top:24px;font:500 15px/1.65 Inter">{p["box"]}</div>')
        if p["disc"]:
            parts.append(f'<div style="font:400 13px/1.6 Inter;color:#5B6661;margin-top:20px">{H(p["disc"])}</div>')
    else:
        parts.append('<div style="margin-top:16px">' + md_to_html(x["body"]) + "</div>")
        parts.append(sources_html(x["fm"].get("sources")))
    parts.append('<div style="background:radial-gradient(130% 160% at 20% 15%,#168240 0%,#15803D 62%,#126B33 100%);border-radius:18px;padding:28px 32px;margin-top:36px;display:flex;align-items:center;gap:20px;flex-wrap:wrap">'
                 '<div style="flex:1;min-width:240px"><div style="font:800 19px Manrope,sans-serif;color:#FFFFFF">Real formatda məşq et</div><div style="font:400 13px Inter;color:#FFFFFF;margin-top:4px">İzahlı suallar, sınaq imtahanları, pulsuz başlanğıc.</div></div>'
                 '<a href="/#yukle" data-kd-store="blog_cta" style="padding:13px 26px;background:#FFFFFF;border-radius:12px;font:600 14px Inter;color:#15803D;flex:none">Tətbiqi yüklə</a></div>')
    inner = "\n".join(x for x in parts if x)
    return (f'{MARK}{x["kind"]}:{x["slug"]} -->\n<!-- M1 -->\n<div id="m1" style="max-width:1120px;margin:0 auto;padding:48px 32px 0;scroll-margin-top:80px">\n'
            '<div style="background:#FFFFFF;border-radius:24px;box-shadow:0 2px 16px rgba(28,35,33,.07);padding:56px 0">\n'
            '<div style="max-width:680px;margin:0 auto;padding:0 32px">\n' + inner + '\n</div>\n</div>\n</div>\n\n\n')


def related(x, allp):
    same = [q for q in allp if q["slug"] != x["slug"] and q["cat"] == x["cat"]]
    other = [q for q in allp if q["slug"] != x["slug"] and q["cat"] != x["cat"]]
    pick = (same + other)[:3]
    a = lambda u, t: f'<a href="{u}" style="display:block;padding:14px 16px;border:1px solid #E4E8E2;border-radius:14px;background:#FFF;color:#1C2321;font:600 14px Inter,sans-serif;line-height:1.45">{H(t)}</a>'
    links = "".join(a(f'/bloq-{q["slug"]}', q["title"]) for q in pick)
    return ('<section class="kd-related" style="max-width:760px;margin:8px auto 40px;padding:0 20px"><div style="font:700 15px Manrope,sans-serif;margin:0 0 12px">Oxşar yazılar</div><div style="display:grid;gap:10px">'
            + links + '</div><div style="margin-top:14px;font:500 13px Inter,sans-serif"><a href="/bloq">← Bütün yazılar</a> · <a href="/#yukle">Keçdim-i yüklə</a></div></section>')


def build(x, allp):
    url = f'{SITE}/bloq-{x["slug"]}'
    s = tpl
    s = re.sub(r"<title>.*?</title>", lambda m: f'<title>{H(x["title"])} | Keçdim</title>', s, count=1, flags=re.S)
    s = re.sub(r'(<meta name="description" content=")[^"]*', lambda m: m.group(1) + H(x["desc"]), s)
    s = re.sub(r'(<meta property="og:title" content=")[^"]*', lambda m: m.group(1) + H(x["title"]) + " | Keçdim", s)
    s = re.sub(r'(<meta property="og:description" content=")[^"]*', lambda m: m.group(1) + H(x["desc"]), s)
    s = seo.set_canonical(s, url)
    s = seo.set_meta(s, "property", "og:url", url)
    s = seo.strip_ld(s)
    s = re.sub(r'<meta property="article:[a-z_]+" content="[^"]*">\n?', "", s)
    a = s.index("<!-- M1")
    a0 = s.rfind(MARK, 0, a)
    a = a0 if a0 >= 0 and a - a0 < 120 else a
    b = s.index("<!-- FOOTER -->")
    s = s[:a] + article_body(x) + s[b:]
    s = re.sub(r'<section class="kd-related".*?</section>', lambda m: related(x, allp), s, flags=re.S)
    return s


def main():
    allp = all_posts()
    seen = set()
    written = []
    for x in allp:
        if x["slug"] in seen:
            print(f"⚠️  təkrar slug atlandı: {x['slug']}")
            continue
        seen.add(x["slug"])
        f = R / f'bloq-{x["slug"]}.html'
        if x["kind"] == "md" and f.exists() and f"{MARK}md:{x['slug']} " not in f.read_text(encoding="utf-8"):
            print(f"⚠️  {f.name} mövcuddur və markdown-dan yaradılmayıb — üzərinə yazılmadı")
            continue
        f.write_text(build(x, allp), encoding="utf-8")
        written.append((x, f))

    # bloq.html siyahısı (köhnə NEWPOSTS bloku silinib yenidən yazılır)
    bl = (R / "bloq.html").read_text(encoding="utf-8")
    if "<!--NEWPOSTS-->" in bl:
        bl = re.sub(r"<!--NEWPOSTS-->.*?<!--/NEWPOSTS-->\n?", "", bl, flags=re.S)
    rows = []
    for x, _ in written:
        col = CAT_COLOR.get(x["cat"], "#15803D")
        rows.append(f'<a href="/bloq-{x["slug"]}" style="display:flex;align-items:center;gap:18px;padding:18px 0;color:#1C2321">'
                    f'<span style="width:118px;flex:none;font:600 10.5px Inter,sans-serif;color:{col};letter-spacing:.5px">{H(x["cat"])}</span>'
                    f'<span style="flex:1;font:600 15px/1.4 Inter,sans-serif">{H(x["title"])}</span>'
                    f'<span style="font:400 12px Inter,sans-serif;color:#6B7671;flex:none">{x["min"]} dəq · {x["human"]}</span>'
                    '<span style="color:#15803D;font:600 15px Inter,sans-serif;flex:none">→</span></a>')
    block = "<!--NEWPOSTS-->\n" + "\n".join(rows) + "\n<!--/NEWPOSTS-->\n"
    m = bl.index("<!-- NEWSLETTER -->")
    close = bl.rfind("</div>", 0, m)
    close = bl.rfind("</div>", 0, close)
    bl = bl[:close] + block + bl[close:]
    (R / "bloq.html").write_text(bl, encoding="utf-8")

    # SEO keçidi (yalnız toxunulan fayllar + indeks): JSON-LD, breadcrumb, şrift, kontrast, təmiz URL
    for _, f in written:
        seo.process_file(f)
    seo.process_file(R / "bloq.html")
    print(len(written), "yazı yazıldı (", sum(1 for x, _ in written if x["kind"] == "md"), "markdown)")


if __name__ == "__main__":
    main()
