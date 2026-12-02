#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Keçdim — texniki SEO keçidi (Faza 1, 02.12.2026 auditinə cavab).

Hər addım İDEMPOTENTDİR: eyni fayla təkrar işlədilsə nəticə dəyişmir. `build.py --post`
(və `tools/gen_posts.py`) bunu çağırır; ayrıca da işləyir:  python3 tools/seo.py

Nəyi düzəldir (audit nömrələri):
  1. `.html` → təmiz URL (canonical, og:url, daxili linklər). Vercel `cleanUrls:true` `.html`-i
     308 ilə atır, deməli `.html`-ə işarə edən hər siqnal lazımsız redirect idi.
  2. Bloq yazıları və /bloq: `<div>` başlıqları → `<h1>/<h2>` (görünüş eyni — `margin:0` + eyni `font`).
  3. JSON-LD: Article (author = Organization «Keçdim redaksiyası», publisher = Keçdim, tarixlər,
     image), /bloq → CollectionPage+Blog, BreadcrumbList, Organization(sameAs) bir @id ilə.
  4. privacy/support: description + canonical + OG; confirmed: noindex.
  5. CLS: Google Fonts (render-bloklayıcı, display=swap) → öz domenində `/fonts/*.woff2` + preload +
     metrikası uyğunlaşdırılmış fallback. Kök səbəb: inline `font:400 16px/1.75 Inter` yazılarında
     generik fallback YOXDUR → şrift gələnə qədər brauzer Times göstərir, gələndə mətn yenidən sətirlənir
     (ölçülüb: CLS 0.285 → 0.002, bax hesabat).
  6. Kontrast: mətn rəngləri WCAG AA-ya (#16A34A→#15803D və s.), mətn içi linklərə underline.
"""
from __future__ import annotations

import datetime as dt
import html as htmllib
import json
import re
import subprocess
from pathlib import Path

R = Path(__file__).resolve().parent.parent
SITE = "https://kecdim.az"
ORG_ID = SITE + "/#org"
WEBSITE_ID = SITE + "/#website"
APP_STORE = "https://apps.apple.com/az/app/ke%C3%A7dim/id6793411739"
PLAY_STORE = "https://play.google.com/store/apps/details?id=az.kecdim"
INSTAGRAM = "https://www.instagram.com/kecdimapp/"
OG_IMAGE = SITE + "/og-image.png"          # 1024×500 (səhifələrdəki og:image:width/height ilə eyni)
SAME_AS = [INSTAGRAM, APP_STORE, PLAY_STORE]  # yalnız təsdiqlənmiş hesablar/linklər

AZ_MONTHS = {m: i + 1 for i, m in enumerate(
    "yanvar fevral mart aprel may iyun iyul avqust sentyabr oktyabr noyabr dekabr".split())}
DATE_RE = re.compile(r"(\d{1,2}) (%s) (20\d\d)" % "|".join(AZ_MONTHS))

# Bu qovluqlardakı *.html səhifə sayılır (kök + alt qovluqlar)
PAGE_DIRS = ["", "imtahanlar", "yol-nisanlari", "movzular"]
SKIP = {"404.html"}


# ─────────────────────────────── ümumi köməkçilər ───────────────────────────────
def all_pages() -> list[Path]:
    out = []
    for d in PAGE_DIRS:
        base = R / d if d else R
        if base.is_dir():
            out += sorted(p for p in (base.glob("*.html") if not d else base.rglob("*.html")))
    return out


def url_of(path: Path) -> str:
    rel = path.relative_to(R).as_posix()
    if rel == "index.html":
        return SITE + "/"
    return SITE + "/" + rel[:-5]


def iso(d: dt.date) -> str:
    return d.isoformat()


def parse_dates(text: str) -> list[dt.date]:
    out = []
    for m in DATE_RE.finditer(text):
        try:
            out.append(dt.date(int(m.group(3)), AZ_MONTHS[m.group(2)], int(m.group(1))))
        except ValueError:
            pass
    return out


def jsonld(obj) -> str:
    return '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "</script>"


def strip_ld(s: str) -> str:
    return re.sub(r'<script type="application/ld\+json">.*?</script>\s*', "", s, flags=re.S)


def add_before_head_end(s: str, block: str) -> str:
    return s.replace("</head>", block + "\n</head>", 1)


def set_meta(s: str, attr: str, key: str, value: str) -> str:
    """`<meta property|name="key" content="…">` — varsa dəyişdirir, yoxsa </head>-dən əvvəl əlavə edir."""
    v = htmllib.escape(value, quote=True)
    pat = re.compile(r'<meta %s="%s" content="[^"]*">' % (attr, re.escape(key)))
    tag = f'<meta {attr}="{key}" content="{v}">'
    if pat.search(s):
        return pat.sub(lambda m: tag, s, count=1)
    return add_before_head_end(s, tag)


def set_canonical(s: str, url: str) -> str:
    tag = f'<link rel="canonical" href="{url}">'
    if re.search(r'<link rel="canonical" href="[^"]*">', s):
        return re.sub(r'<link rel="canonical" href="[^"]*">', lambda m: tag, s, count=1)
    return add_before_head_end(s, tag)


def title_of(s: str) -> str:
    m = re.search(r"<title>(.*?)</title>", s, re.S)
    return htmllib.unescape(m.group(1).strip()) if m else ""


def desc_of(s: str) -> str:
    m = re.search(r'<meta name="description" content="([^"]*)"', s)
    return htmllib.unescape(m.group(1)) if m else ""


# ───────────────────────────── 1. təmiz URL normallaşdırması ─────────────────────────────
_HREF_RE = re.compile(
    r'''(href=["'])((?:https://kecdim\.az)?)(/?)([A-Za-z0-9_\-/]*[A-Za-z0-9_\-])\.html((?:[?#][^"']*)?)(["'])''')
_ABS_RE = re.compile(r"https://kecdim\.az/([A-Za-z0-9_\-/]*[A-Za-z0-9_\-])\.html")


def normalize_urls(s: str) -> str:
    def href(m):
        pre, host, slash, path, tail, q = m.groups()
        if path == "index":
            path = ""
        return f'{pre}{host}/{path}{tail}{q}' if path else f'{pre}{host}/{tail}{q}'

    s = _HREF_RE.sub(href, s)
    s = _ABS_RE.sub(lambda m: SITE + ("/" if m.group(1) == "index" else "/" + m.group(1)), s)
    return s


# ─────────────────────────────── 5. şriftlər / CLS ───────────────────────────────
_RANGES = {d["name"]: d["ur"].replace(", ", ",") for d in json.loads((R / "fonts" / "ranges.json").read_text(encoding="utf-8"))}
FONT_FILES = {  # fayl → (family, weight aralığı, unicode-range) — Google Fonts latin/latin-ext (OFL lisenziyası)
    "inter-latin": ("Inter", "400 700", _RANGES["inter-latin"]),
    "inter-latin-ext": ("Inter", "400 700", _RANGES["inter-latin-ext"]),
    "manrope-latin": ("Manrope", "700 800", _RANGES["manrope-latin"]),
    "manrope-latin-ext": ("Manrope", "700 800", _RANGES["manrope-latin-ext"]),
}
FOOT_FONTS = {  # yalnız altlıqdakı «PROTECH» loqo yazısı (latin)
    "archivo-latin": ("Archivo", "600 700"),
    "plexmono-400-latin": ("IBM Plex Mono", "400"),
    "plexmono-500-latin": ("IBM Plex Mono", "500"),
}
_LATIN_UR = FONT_FILES["inter-latin"][2]
PRELOAD = ["inter-latin", "inter-latin-ext", "manrope-latin", "manrope-latin-ext"]

# Fallback-lar Arial üzərində `size-adjust` ilə — Inter/Manrope-nin real en ölçüsü Chrome-da ölçüldü
# (Inter 400/500 ≈ Arial×1.055; Inter 600+ və Manrope 700/800 ≈ Arial Bold×1.01).
_FALLBACK = (
    '@font-face{font-family:"Inter Fallback";font-weight:400 500;src:local("Arial"),local("ArialMT"),local("Helvetica");size-adjust:105.5%;ascent-override:90%;descent-override:22.4%;line-gap-override:0%}'
    '@font-face{font-family:"Inter Fallback";font-weight:600 800;src:local("Arial Bold"),local("Arial-BoldMT"),local("Helvetica Bold");size-adjust:101%;ascent-override:95.9%;descent-override:23.9%;line-gap-override:0%}'
    '@font-face{font-family:"Manrope Fallback";font-weight:600 800;src:local("Arial Bold"),local("Arial-BoldMT"),local("Helvetica Bold");size-adjust:101%;ascent-override:105.5%;descent-override:29.7%;line-gap-override:0%}')
# 🔴 Bloq səhifələrinin mətni `style="font:400 16px/1.75 Inter"` — generik fallback yoxdur (→ Times).
# Atributları dəyişmək `[style*=…]` mobil seçicilərini sındırardı; ona görə !important qaydası.
_STACK_RULE = ('[style*="Inter"]{font-family:Inter,"Inter Fallback",Arial,sans-serif!important}'
               '[style*="Manrope"]{font-family:Manrope,"Manrope Fallback",Arial,sans-serif!important}')


def _face(fam: str, name: str, weight: str, ur: str) -> str:
    return (f'@font-face{{font-family:{fam if " " not in fam else chr(34) + fam + chr(34)};font-style:normal;'
            f'font-weight:{weight};font-display:swap;src:url(/fonts/{name}.woff2) format("woff2");unicode-range:{ur}}}')


def fonts_css(with_footer: bool) -> str:
    css = _FALLBACK
    for name, (fam, w, ur) in FONT_FILES.items():
        css += _face(fam, name, w, ur)
    if with_footer:
        for name, (fam, w) in FOOT_FONTS.items():
            css += _face(fam, name, w, _LATIN_UR)
    return css + _STACK_RULE


def self_host_fonts(s: str) -> str:
    """Google Fonts <link>-i + preconnect-ləri öz şriftlərimizlə əvəz et (bir dəfə)."""
    if 'id="kd-fonts"' in s:
        return s
    if "fonts.googleapis.com/css2" not in s:
        return s
    s = re.sub(r'<link rel="preconnect" href="https://fonts\.(?:googleapis|gstatic)\.com"(?: crossorigin)?>\s*', "", s)
    pre = "".join(f'<link rel="preload" as="font" type="font/woff2" href="/fonts/{n}.woff2" crossorigin>' for n in PRELOAD)
    block = pre + '<style id="kd-fonts">' + fonts_css("Archivo" in s) + "</style>"
    return re.sub(r'<link href="https://fonts\.googleapis\.com/css2[^"]*" rel="stylesheet">', lambda m: block, s, count=1)


def landing_css_fallbacks(s: str) -> str:
    """Landing/imtahan/bilik-bazası CSS-i: `font:600 16px Inter` kimi bəyanlarda generik fallback YOXDUR
    (→ Times → şrift gələndə sürüşmə). Yalnız `:root{--g:` olan əsas <style> blokunda, sinif qaydalarında
    (atribut seçicisi yoxdur) fallback əlavə olunur."""
    def fix(m):
        css = m.group(2)
        if "[style*=" in css:
            return m.group(0)
        css = css.replace('Manrope,Inter,sans-serif', 'Manrope,"Manrope Fallback",Inter,"Inter Fallback",sans-serif')
        css = css.replace('Inter,system-ui,sans-serif', 'Inter,"Inter Fallback",system-ui,sans-serif')
        css = re.sub(r'(?<![\w"-])Manrope(?=\s*[;}])', 'Manrope,"Manrope Fallback",Arial,sans-serif', css)
        css = re.sub(r'(?<![\w"-])Inter(?=\s*[;}])', 'Inter,"Inter Fallback",Arial,sans-serif', css)
        css = re.sub(r'(?<![\w"-])Manrope,sans-serif', 'Manrope,"Manrope Fallback",sans-serif', css)
        css = re.sub(r'(?<![\w"-])Inter,sans-serif', 'Inter,"Inter Fallback",sans-serif', css)
        return m.group(1) + css + m.group(3)
    return re.sub(r'(<style>)(:root\{--g:.*?)(</style>)', fix, s, count=1, flags=re.S) if "<style>:root{--g:" in s else \
        re.sub(r'(<style>)((?:(?!</style>).)*?:root\{--g:.*?)(</style>)', fix, s, count=1, flags=re.S)


# ─────────────────────────────── 6. kontrast / a11y ───────────────────────────────
A11Y_CSS = ('<style id="kd-a11y">'
            '[style*="16px/1.75"] a,[style*="16px/1.9"] a,[style*="15px/1.75"] a,[style*="15px/1.65"] a,'
            '[style*="14px/1.6"] a{text-decoration:underline;text-underline-offset:3px}'
            '</style>')
_GRAD_OLD = "radial-gradient(130% 160% at 20% 15%,#1FB25A 0%,#16A34A 62%,#149244 100%)"
_GRAD_NEW = "radial-gradient(130% 160% at 20% 15%,#168240 0%,#15803D 62%,#126B33 100%)"


def contrast_fix(s: str) -> str:
    """Yalnız açıq fonlu hissədə (altlıqdan əvvəl) — altlıq tünddür, orada #16A34A/#22C55E yaxşıdır."""
    cut = s.find("<!-- FOOTER")
    head, tail = (s, "") if cut < 0 else (s[:cut], s[cut:])
    for old, new in (("color:#16A34A", "color:#15803D"), ("color:#9AA49D", "color:#6B7671"),
                     ("color:#0D9488", "color:#0F766E"), ("color:#65A30D", "color:#4D7C0F"),
                     ("color:rgba(255,255,255,.85)", "color:#FFFFFF"), (_GRAD_OLD, _GRAD_NEW),
                     # tünd-tonlu kartlarda (rgba fon) rəng 4.5-in altında idi
                     ("color:#C43B40", "color:#B02A30"),
                     ("background:#E5484D;display:flex;align-items:center;justify-content:center;font:600 12px Inter;color:#FFF",
                      "background:#C43B40;display:flex;align-items:center;justify-content:center;font:600 12px Inter;color:#FFF"),
                     ('color:#15803D;margin-top:8px">', 'color:#166534;margin-top:8px">'),
                     ('font:800 14px Manrope,sans-serif;color:#15803D">K', 'font:800 14px Manrope,sans-serif;color:#166534">K')):
        head = head.replace(old, new)
    head = head.replace("a{color:#16A34A;text-decoration:none}a:hover{color:#15803D}",
                        "a{color:#15803D;text-decoration:none}a:hover{color:#166534}")
    # #6B7671 açıq fonda 4.5-i təzəcə keçir (kart fonlarında keçmir) → landing-in --mut rəngi
    head = head.replace("color:#6B7671", "color:#5B6661")
    out = head + tail
    if 'id="kd-a11y"' not in out:
        out = add_before_head_end(out, A11Y_CSS)
    return out


def blog_footer_links(s: str) -> str:
    """Bloq altlığına bilik bazası linkləri (daxili linkləmə) — «TƏTBİQ» sütununa, bir dəfə."""
    if 'href="/yol-nisanlari"' in s.split("<!-- FOOTER", 1)[-1]:
        return s
    anchor = '<a href="/#qiymet" style="color:#DCE3DC">Qiymət</a>'
    add = ('<a href="/yol-nisanlari" style="color:#DCE3DC">Yol nişanları</a>'
           '<a href="/nisan-ferqleri" style="color:#DCE3DC">Nişan fərqləri</a>'
           '<a href="/movzular" style="color:#DCE3DC">Mövzular</a>')
    return s.replace(anchor, anchor + "\n" + add, 1) if anchor in s else s


# ─────────────────────────────── 2. başlıq semantikası ───────────────────────────────
def semantic_blog_post(s: str) -> str:
    s = re.sub(r'<div style="(font:800 34px/1\.25 Manrope,sans-serif;[^"]*)">(.*?)</div>',
               lambda m: f'<h1 style="margin:0;{m.group(1)}">{m.group(2)}</h1>', s, count=1, flags=re.S)
    s = re.sub(r'<div style="(font:800 22px Manrope,sans-serif;(?!color)[^"]*)">((?:(?!</div>).)*)</div>',
               lambda m: f'<h2 style="margin:0;{m.group(1)}">{m.group(2)}</h2>', s, flags=re.S)
    if "<h2" not in s:  # bəzi yazılarda yalnız <h3> var (H1-dən sonra H3 = başlıq sırası pozuntusu)
        s = re.sub(r"<h3 style=\"([^\"]*)\">(.*?)</h3>", r'<h2 style="\1">\2</h2>', s, flags=re.S)
    return s


def semantic_bloq_index(s: str) -> str:
    s = re.sub(r'<div style="(font:800 44px/1\.15 Manrope,sans-serif;[^"]*)">(.*?)</div>',
               lambda m: f'<h1 style="margin:0;{m.group(1)}">{m.group(2)}</h1>', s, count=1, flags=re.S)
    s = re.sub(r'<div style="(font:800 26px Manrope,sans-serif;letter-spacing:-\.5px)">(Bütün məqalələr)</div>',
               lambda m: f'<h2 style="margin:0;{m.group(1)}">{m.group(2)}</h2>', s, count=1)
    return s


# ─────────────────────────────── 3. strukturlaşdırılmış data ───────────────────────────────
def org_node() -> dict:
    return {"@type": "Organization", "@id": ORG_ID, "name": "Keçdim", "legalName": "PROTECH SOLUTIONS GROUP, MMC",
            "url": SITE + "/",
            "logo": {"@type": "ImageObject", "url": SITE + "/img/app-icon-180.png", "width": 180, "height": 180},
            "sameAs": SAME_AS, "email": "info@pro-tech.az", "telephone": "+994993695333",
            "parentOrganization": {"@type": "Organization", "name": "Protech", "url": "https://pro-tech.az"}}


def website_node() -> dict:
    # SearchAction QƏSDƏN yoxdur — saytda axtarış yoxdur (audit §1.3)
    return {"@type": "WebSite", "@id": WEBSITE_ID, "url": SITE + "/", "name": "Keçdim", "inLanguage": "az",
            "publisher": {"@id": ORG_ID}}


def breadcrumb_node(items: list[tuple[str, str]]) -> dict:
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(items)]}


def short_title(t: str) -> str:
    return re.sub(r"\s*\|\s*Keçdim\s*$", "", t).strip()


def crumb_bar(items: list[tuple[str, str]], style: str) -> str:
    parts = []
    for i, (n, u) in enumerate(items):
        n = htmllib.escape(n)
        if i == len(items) - 1:
            parts.append(f'<span aria-current="page">{n}</span>')
        else:
            parts.append(f'<a href="{u.replace(SITE, "") or "/"}" style="color:#15803D">{n}</a>')
    return f'<nav id="kd-crumb" aria-label="Breadcrumb" style="{style}">' + " › ".join(parts) + "</nav>"


_BACK_BAR = re.compile(
    r'<div style="max-width:1120px;margin:0 auto;padding:28px 32px 0"><a href="/bloq(?:\.html)?" '
    r'style="font:600 14px Inter,sans-serif;color:#(?:16A34A|15803D)">‹ Bütün məqalələr</a></div>\s*')


def process_blog_post(path: Path, s: str) -> str:
    url = url_of(path)
    title = title_of(s)
    headline = short_title(title)
    descr = desc_of(s)
    s = semantic_blog_post(s)
    # tarixlər: görünən bayline-dan (həqiqət mənbəyi); «Yeniləndi» yoxdursa dateModified = dərc tarixi
    byline = re.search(r'(\d+ dəq oxu</span>.*?</div>)', s, re.S)
    dates = parse_dates(byline.group(1)) if byline else []
    published = dates[0] if dates else None
    modified = max(dates) if dates else None
    cat_m = re.search(r'<span style="font:600 12px Inter;color:#[0-9A-Fa-f]{6};letter-spacing:\.5px">([^<]+)</span>', s)
    section = cat_m.group(1).strip() if cat_m else None
    m1 = re.search(r'<h1.*?(?=<!-- FOOTER)', s, re.S)
    words = len(re.sub(r"<[^>]+>", " ", m1.group(0)).split()) if m1 else None

    article = {"@type": "Article", "@id": url + "#article", "headline": headline, "description": descr,
               "inLanguage": "az-AZ", "url": url, "mainEntityOfPage": {"@type": "WebPage", "@id": url},
               "image": {"@type": "ImageObject", "url": OG_IMAGE, "width": 1024, "height": 500},
               "author": {"@type": "Organization", "name": "Keçdim redaksiyası", "url": SITE + "/"},
               "publisher": {"@type": "Organization", "@id": ORG_ID, "name": "Keçdim",
                             "logo": {"@type": "ImageObject", "url": SITE + "/img/app-icon-180.png"}},
               "isPartOf": {"@id": SITE + "/bloq#blog"}}
    if published:
        article["datePublished"] = iso(published)
        article["dateModified"] = iso(modified)
    if section:
        article["articleSection"] = section
    if words:
        article["wordCount"] = words
    crumbs = [("Keçdim", SITE + "/"), ("Bloq", SITE + "/bloq"), (headline, url)]
    graph = {"@context": "https://schema.org", "@graph": [article, breadcrumb_node(crumbs), org_node()]}
    s = strip_ld(s)
    s = add_before_head_end(s, jsonld(graph))
    if published:
        s = set_meta(s, "property", "article:published_time", iso(published))
        s = set_meta(s, "property", "article:modified_time", iso(modified))
    if section:
        s = set_meta(s, "property", "article:section", section)
    # breadcrumb UI: köhnə «‹ Bütün məqalələr» zolaqları (bəzi yazılarda 2 dənə idi) bir breadcrumb ilə əvəz olunur
    bar = crumb_bar(crumbs, "max-width:1120px;margin:0 auto;padding:28px 32px 0;font:600 14px Inter,sans-serif;color:#5B6661")
    if 'id="kd-crumb"' in s:
        s = re.sub(r'<nav id="kd-crumb".*?</nav>', lambda m: bar, s, count=1, flags=re.S)
    elif _BACK_BAR.search(s):
        s = _BACK_BAR.sub(lambda m: bar + "\n", s, count=1)
    if _BACK_BAR.search(s):
        s = _BACK_BAR.sub("", s)
    return s


def process_bloq_index(path: Path, s: str) -> str:
    url = url_of(path)
    s = semantic_bloq_index(s)
    posts, seen = [], set()
    for m in re.finditer(r'href="/(bloq-[a-z0-9-]+)"', s):
        if m.group(1) in seen:
            continue
        seen.add(m.group(1))
        f = R / (m.group(1) + ".html")
        if f.exists():
            ps = f.read_text(encoding="utf-8")
            posts.append((SITE + "/" + m.group(1), short_title(title_of(ps))))
    node = {"@type": ["CollectionPage", "Blog"], "@id": SITE + "/bloq#blog", "url": url, "name": short_title(title_of(s)),
            "description": desc_of(s), "inLanguage": "az-AZ", "isPartOf": {"@id": WEBSITE_ID},
            "publisher": {"@id": ORG_ID},
            "mainEntity": {"@type": "ItemList", "numberOfItems": len(posts), "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "url": u, "name": n} for i, (u, n) in enumerate(posts)]}}
    graph = {"@context": "https://schema.org", "@graph": [
        node, breadcrumb_node([("Keçdim", SITE + "/"), ("Bloq", url)]), org_node(), website_node()]}
    s = strip_ld(s)
    return add_before_head_end(s, jsonld(graph))


LEGAL = {  # fayl → (breadcrumb adı, description yoxdursa)
    "privacy.html": ("Məxfilik siyasəti",
                     "Keçdim tətbiqi və saytı hansı məlumatları toplayır, nə üçün istifadə edir, nə qədər saxlayır və hesabı necə silmək olar. Məxfilik siyasəti və istifadəçi hüquqları."),
    "support.html": ("Dəstək",
                     "Keçdim dəstək: nəticələr, imtahan tarixi, hesabın silinməsi və oflayn işləmə haqqında tez-tez verilən suallar. Adətən 24–48 saat ərzində cavab veririk: info@pro-tech.az."),
    "terms.html": ("İstifadə şərtləri", None),
    "odenis.html": ("Abunə və ödəniş", None),
}


def process_legal(path: Path, s: str) -> str:
    name, default_desc = LEGAL[path.name]
    url = url_of(path)
    if default_desc and not desc_of(s):
        s = add_before_head_end(s, f'<meta name="description" content="{htmllib.escape(default_desc, quote=True)}">')
    title, descr = title_of(s), desc_of(s)
    s = set_canonical(s, url)
    s = set_meta(s, "property", "og:type", "website")
    s = set_meta(s, "property", "og:site_name", "Keçdim")
    s = set_meta(s, "property", "og:locale", "az_AZ")
    s = set_meta(s, "property", "og:title", title)
    s = set_meta(s, "property", "og:description", descr)
    s = set_meta(s, "property", "og:url", url)
    s = set_meta(s, "property", "og:image", OG_IMAGE)
    s = set_meta(s, "name", "twitter:card", "summary_large_image")
    s = strip_ld(s)
    graph = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "@id": url, "url": url, "name": title, "description": descr, "inLanguage": "az",
         "isPartOf": {"@id": WEBSITE_ID}},
        breadcrumb_node([("Keçdim", SITE + "/"), (name, url)]), org_node(), website_node()]}
    return add_before_head_end(s, jsonld(graph))


def process_flow(path: Path, s: str) -> str:
    """confirmed / odenis-netice / plus — axın səhifələri indekslənməməlidir."""
    if path.name in ("confirmed.html",) and 'name="robots"' not in s:
        s = add_before_head_end(s, '<meta name="robots" content="noindex,nofollow">')
    return s


# ─────────────────────────────── ana keçid ───────────────────────────────
def process_file(path: Path) -> bool:
    if path.name in SKIP:
        return False
    s0 = path.read_text(encoding="utf-8")
    s = normalize_urls(s0)
    rel = path.relative_to(R).as_posix()
    if path.name.startswith("bloq-") and "/" not in rel:
        s = self_host_fonts(s)
        s = process_blog_post(path, s)
        s = contrast_fix(s)
        s = blog_footer_links(s)
    elif rel == "bloq.html":
        s = self_host_fonts(s)
        s = process_bloq_index(path, s)
        s = contrast_fix(s)
        s = blog_footer_links(s)
    elif path.name in LEGAL and "/" not in rel:
        s = process_legal(path, s)
    elif path.name in ("confirmed.html", "plus.html", "odenis-netice.html"):
        s = process_flow(path, s)
    else:
        s = self_host_fonts(s)   # ana səhifə, imtahan və bilik bazası səhifələri
        s = landing_css_fallbacks(s)
    # canonical hər yerdə fayl yoluna uyğun təmiz URL olmalıdır (qeyri-axın səhifələri)
    if re.search(r'<link rel="canonical" href="[^"]*">', s) and path.name not in ("odenis-netice.html",):
        s = set_canonical(s, url_of(path))
        s = set_meta(s, "property", "og:url", url_of(path)) if 'property="og:url"' in s else s
    if s != s0:
        path.write_text(s, encoding="utf-8")
        return True
    return False


def patch_landing_source() -> None:
    """site-src/index.html — ana səhifənin MƏNBƏYİ: URL-lər + Organization(sameAs) + WebSite."""
    f = R / "site-src" / "index.html"
    if not f.exists():
        return
    s0 = f.read_text(encoding="utf-8")
    s = normalize_urls(s0)
    s = s.replace('"logo":"https://kecdim.az/img/app-icon-180.png"',
                  '"logo":{"@type":"ImageObject","url":"https://kecdim.az/img/app-icon-180.png","width":180,"height":180}')
    if '"sameAs"' not in s:
        s = s.replace('"email":"info@pro-tech.az"', '"sameAs":' + json.dumps(SAME_AS) + ',"email":"info@pro-tech.az"', 1)
    if '"@type":"WebSite"' not in s:
        s = s.replace('{"@type":"MobileApplication"',
                      '{"@type":"WebSite","@id":"https://kecdim.az/#website","url":"https://kecdim.az/","name":"Keçdim","inLanguage":"az","publisher":{"@id":"https://kecdim.az/#org"}},\n{"@type":"MobileApplication"', 1)
    if s != s0:
        f.write_text(s, encoding="utf-8")


def run_all() -> dict:
    patch_landing_source()
    changed = 0
    pages = all_pages()
    for p in pages:
        if process_file(p):
            changed += 1
    return {"pages": len(pages), "changed": changed}


# ─────────────────────────────── sitemap (real lastmod) ───────────────────────────────
NOT_IN_SITEMAP = {"confirmed.html", "odenis-netice.html", "get.html", "plus.html"}  # axın / yönləndirmə / noindex


def _git_date(path: Path) -> dt.date | None:
    """Faylın ƏSL məzmun tarixi = onu dəyişən son commit (mexaniki «SEO-NORM:» commit-ləri sayılmır)."""
    try:
        out = subprocess.run(["git", "log", "-1", "--format=%cs", "--invert-grep", "--grep=^SEO-NORM",
                              "--", str(path.relative_to(R))], cwd=R, capture_output=True, text=True, timeout=20).stdout.strip()
        return dt.date.fromisoformat(out) if out else None
    except Exception:
        return None


KB_ROOTS = ("yol-nisanlari", "movzular", "nisan-ferqleri")


def lastmod(path: Path) -> str:
    rel = path.relative_to(R).as_posix()
    if rel.startswith(KB_ROOTS):   # bilik bazası: məzmun = DB snapshot-ının tarixi (kb_data.json → fetched_at)
        try:
            return json.loads((R / "tools" / "kb_data.json").read_text(encoding="utf-8"))["fetched_at"]
        except Exception:
            pass
    s = path.read_text(encoding="utf-8")
    if path.name.startswith("bloq-"):
        m = re.search(r'"dateModified":"(\d{4}-\d\d-\d\d)"', s)
        if m:
            return m.group(1)
    m = re.search(r"Son yenilənmə: (\d{1,2} \w+ 20\d\d)", s)
    if m:
        d = parse_dates(m.group(1))
        if d:
            return iso(d[0])
    g = _git_date(path)
    if g:
        return iso(g)
    return iso(dt.date.fromtimestamp(path.stat().st_mtime))


def indexable(path: Path) -> bool:
    s = path.read_text(encoding="utf-8")
    return not re.search(r'<meta name="robots" content="[^"]*noindex', s)


def sitemap_urls() -> list[tuple[str, str]]:
    order = {"index.html": 0, "bloq.html": 1}
    pages = [p for p in all_pages() if p.name not in NOT_IN_SITEMAP | SKIP and indexable(p)]
    pages.sort(key=lambda p: (order.get(p.relative_to(R).as_posix(), 9), p.relative_to(R).parts[0] != "imtahanlar",
                              p.relative_to(R).as_posix()))
    return [(url_of(p), lastmod(p)) for p in pages]


def write_sitemap() -> int:
    urls = sitemap_urls()
    sm = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          + "".join(f"  <url><loc>{u}</loc><lastmod>{d}</lastmod></url>\n" for u, d in urls) + "</urlset>\n")
    (R / "sitemap.xml").write_text(sm, encoding="utf-8")
    return len(urls)


AI_BOTS = ["GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-SearchBot", "Claude-User", "anthropic-ai",
           "PerplexityBot", "Perplexity-User", "Google-Extended", "Applebot-Extended", "CCBot", "Bytespider",
           "Meta-ExternalAgent", "Amazonbot", "cohere-ai", "DuckAssistBot", "MistralAI-User"]


def write_robots() -> None:
    """Hamıya və AI botlarına AÇIQ icazə (Turanın qərarı 02.12.2026: bloklama yox). Heç bir Disallow yoxdur —
    axın səhifələri (`/get`, `/odenis-netice`, `/confirmed`) səhifə səviyyəsində noindex-dir."""
    body = "User-agent: *\nAllow: /\n\n# AI axtarış / cavab / təlim botlarına açıq icazə (qərar: 02.12.2026)\n"
    body += "".join(f"User-agent: {b}\nAllow: /\n\n" for b in AI_BOTS)
    body += f"Sitemap: {SITE}/sitemap.xml\n"
    (R / "robots.txt").write_text(body, encoding="utf-8")


if __name__ == "__main__":
    print(run_all())
    print("sitemap:", write_sitemap(), "URL")
    write_robots()
