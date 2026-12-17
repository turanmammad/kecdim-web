#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Keçdim veb saytı — dizayn fayllarından statik sayt qurur.

Mənbə: ~/Desktop/KEÇDİM/*.dc.html (Claude Design ixracı)
Hədəf: bu qovluq (GitHub Pages → kecdim.az)

🔴 Niyə skript, əl ilə redaktə deyil: dizayn yenidən ixrac oluna bilər. Əl ilə
düzəlişlər növbəti ixracda itərdi. Bu skript hər dəfə eyni qaydaları tətbiq edir:

  1. `<x-dc>` / `<helmet>` qabığını açır — bunlar dizayn alətinin runtime-ıdır
     (`support.js`), real saytda yeri yoxdur. `helmet` məzmunu `<head>`-ə keçir.
  2. Hər səhifəyə ƏSL `<head>` verir: başlıq, təsvir, canonical, OG/Twitter,
     favicon, dil. Dizayn faylında bunların heç biri yoxdur.
  3. Daxili linkləri çevirir: «Keçdim Landing.dc.html» → «/» və s.
  4. 🔴 Mağaza düymələrini REAL linklərlə əvəz edir — dizaynda hamısı «#elaqe»
     saxtasına gedirdi, yəni yükləmə düyməsi işləmirdi.
  5. Mobil üçün responsiv düzəlişlər əlavə edir (dizayn sabit eni işlədir).
  6. Bloq yazılarına Article strukturlaşdırılmış datası qoşur.

İşlətmə:  python3 build.py          — tam qurma (dizayn mənbəyi lazımdır) + post-proses
          python3 build.py --post   — yalnız post-proses (mənbəsiz; çıxış fayllarına)
"""
import html
import json
import re
import datetime as dt
import shutil
from pathlib import Path

SRC = Path.home() / "Desktop" / "KEÇDİM"
# 🔴 03.11.2026: dizayn qovluğu `~/Desktop/Pro/Keçdim/`-ə köçüb. Oradakı Landing və
# 4 bloq faylı «compressed,dataless»-dir (oxuyanda `Errno 60 Operation timed out`) —
# yəni TAM qurma hazırda mümkün deyil. Canlı mənbə Claude Design layihəsidir
# (`5fbfb99f-a61e-4710-a7ea-37aad4d1b1ed`). Mənbə əlçatmazdırsa `--post` rejimi
# yalnız çıxış fayllarına post-proses qaydalarını tətbiq edir (aşağıda `post()`).
if not SRC.exists():
    SRC = Path.home() / "Desktop" / "Pro" / "Keçdim"
OUT = Path(__file__).resolve().parent
SITE = "https://kecdim.az"


def clean_path(name: str) -> str:
    """Fayl adı → təmiz URL yolu (Vercel cleanUrls:true; `.html` 308 ilə atılır, ona görə
    canonical/sitemap/daxili linklər həmişə təmiz formada olmalıdır)."""
    if name in ("index.html", "", "/"):
        return "/"
    return "/" + (name[:-5] if name.endswith(".html") else name)

# ── Google Analytics 4 ──────────────────────────────────────────────────────
# 🔴 Keçdim üçün GA4 mülkiyyəti HƏLƏ YOXDUR. 22.08.2026-da yaratmağa cəhd edildi:
#   • `ai-agent-office@ai-agent-office-492519` SA GA hesablarını GÖRÜR
#     (Hesabli, EmlakPro, Cashera, Ucuztap), amma mülkiyyət yaratmaqda 403 —
#     onda yalnız oxu icazəsi var, Editor lazımdır.
#   • GA4 Admin API ümumiyyətlə HESAB yarada bilmir (yalnız UI).
#   • Başqa məhsulun mülkiyyətini işlətmək datanı qarışdırardı — edilmədi.
#
# Açmaq üçün İKİ yoldan biri (hər ikisi ~1 dəqiqə):
#   A) analytics.google.com → «Keçdim» hesabı + mülkiyyət yarat → Measurement ID
#      (G-XXXXXXXXXX) götür və aşağıya yaz.
#   B) Mövcud GA hesabına `ai-agent-office@ai-agent-office-492519.iam.gserviceaccount.com`
#      ünvanını **Editor** kimi əlavə et — qalanını skript özü edər.
#
# ID yazılmayana qədər səhifələrə HEÇ BİR sayğac qoyulmur (boş/sınıq teq yox).
GA_ID = "G-FXBNW1V7D0"

APP_STORE = "https://apps.apple.com/az/app/ke%C3%A7dim/id6793411739"
PLAY_STORE = "https://play.google.com/store/apps/details?id=az.kecdim"

# ── Kampaniya izlənməsi (UTM) ───────────────────────────────────────────────
# 🔴 Niyə lazımdır: Play Console-un `store_performance_*_traffic_source.csv`
# hesabatında saytdan gələn BÜTÜN trafik «Other / No UTM source specified»
# kimi görünürdü — yəni saytın Play-ə neçə adam göndərdiyi ÖLÇÜLƏ BİLMİRDİ.
#
# Play: install referrer standartı — `&referrer=<utm sətri, URL-kodlanmış>`.
#       Dəyər Play Console hesabatında «UTM source / UTM campaign» sütunlarına düşür.
# Apple: App Analytics kampaniya linki — `?pt=<provider token>&ct=<kampaniya>&mt=8`.
#       🔴 `ct` TƏK BAŞINA işləmir, Apple `pt`-siz kampaniyanı qeydə almır.
#       `pt` yalnız App Store Connect UI-dan alınır (API-də YOXDUR):
#       ASC → Analytics → Acquisition → Campaigns → «Create Campaign Link» →
#       yaranan URL-dəki `pt=` rəqəmi. Onu aşağıya yazanda linklər avtomatik tamamlanır.
#       Boş qaldıqda `ct` yenə əlavə olunur (zərərsizdir, link işləyir) və Apple
#       tərəfdə ölçmə «Web Referrers → kecdim.az» sətri ilə qalır.
ASC_PROVIDER_TOKEN = ""          # məs. "123456789" — ASC UI-dan
UTM_SOURCE = "kecdim_site"
UTM_MEDIUM = "badge"


def store_url(store: str, campaign: str) -> str:
    """Mağaza linkini kampaniya parametrləri ilə qur.

    store: "apple" | "play" · campaign: məs. "site_hero"
    """
    from urllib.parse import quote
    if store == "play":
        ref = quote(f"utm_source={UTM_SOURCE}&utm_medium={UTM_MEDIUM}"
                    f"&utm_campaign={campaign}", safe="")
        return f"{PLAY_STORE}&referrer={ref}"
    parts = []
    if ASC_PROVIDER_TOKEN:
        parts.append(f"pt={ASC_PROVIDER_TOKEN}")
    parts.append(f"ct={campaign}")
    # 🔴 `mt=8` QƏSDƏN yoxdur: Apple onu 301 ilə atır (ölçüldü 14.09.2026) —
    # hər klikə artıq bir yönləndirmə əlavə edərdi. `ct` isə son URL-də qalır.
    return f"{APP_STORE}?" + "&".join(parts)


# Səhifədəki yerinə görə kampaniya adı: birinci cüt = hero, ikinci = aşağı CTA.
STORE_CAMPAIGNS = ["site_hero", "site_cta"]

# ── Klik ölçməsi (GA4) ──────────────────────────────────────────────────────
# 🔴 03.11.2026: əvvəl `#yukle` (ana səhifənin yükləmə bölməsinə LANGAR) da
# `app_click` sayılırdı — yəni «mağazaya getdi» ilə «ana səhifəyə keçdi» eyni
# hadisə idi və admin paneldəki «CTR → APP» şişirdilmiş çıxırdı.
# İndi:  mağaza linki (apps.apple.com / play.google.com) → `app_click` (+store, placement)
#        `#yukle` langarı                                  → `download_section_click`
# `app_click` adı QƏSDƏN saxlanılıb: `kecdim-supabase/functions/blog-stats` onu oxuyur.
# `a.href` (həll olunmuş URL) oxunur — mobil yönləndirmə skripti linki mağazaya
# çevirəndən sonra da düz sayılsın.
CLICK_JS = (
    '<script>document.addEventListener("click",function(e){var a=e.target.closest&&e.target.closest("a");'
    'if(!a||!window.gtag)return;var h=a.href||"",r=a.getAttribute("href")||"",'
    'p=a.getAttribute("data-kd-store")||"",s=/apps\\.apple\\.com/.test(h)?"apple":/play\\.google\\.com/.test(h)?"play":"";'
    'if(s){gtag("event","app_click",{page_path:location.pathname,link_url:h,store:s,placement:p,transport_type:"beacon"});}'
    'else if(/#yukle$/.test(r)){gtag("event","download_section_click",{page_path:location.pathname,placement:p});}},true);</script>')

# ── səhifə xəritəsi: mənbə → (çıxış, başlıq, təsvir, növ) ───────────────────
PAGES = {
    "Keçdim Landing.dc.html": (
        "index.html",
        "Keçdim — Azərbaycanın imtahan hazırlığı platforması",
        "Sürücülük, buraxılış, Dövlət Qulluğu, MİQ, sertifikasiya və magistratura "
        "imtahanlarına real formatda hazırlaş: 7 500+ sual, sınaq imtahanları, fərdi plan.",
        "website"),
    "Keçdim Bloq.dc.html": (
        "bloq.html",
        "Bloq — imtahana hazırlıq strategiyaları | Keçdim",
        "Sürücülükdən magistraturaya: keçmək üçün lazım olan strategiyalar, qaydalar "
        "və məsləhətlər. Hamısı Azərbaycan dilində.",
        "website"),
    "bloq-dyp-10-sehv.dc.html": (
        "bloq-dyp-10-sehv.html",
        "DYP imtahanında ən çox səhv edilən 10 sual — və niyə | Keçdim",
        "«Dayanmaq» və «durmaq» fərqindən dəmiryolu keçidindəki məsafələrə qədər — "
        "namizədlərin ən çox büdrədiyi suallar izahları ilə.",
        "article"),
    "bloq-dq-alt-qruplar.dc.html": (
        "bloq-dq-alt-qruplar.html",
        "AA-dan BB-yə: Dövlət Qulluğu alt-qrupları arasındakı fərq | Keçdim",
        "Dövlət Qulluğu imtahanının AA, AB, AC, BA və BB alt-qrupları: sual bölgüsü, "
        "müddət və keçid həddi necə fərqlənir.",
        "article"),
    "bloq-5-verdis.dc.html": (
        "bloq-5-verdis.html",
        "İlk dəfədən keçənlərin 5 vərdişi | Keçdim",
        "İmtahandan ilk cəhddə keçən namizədlərin ortaq hazırlıq vərdişləri — "
        "praktik və təkrarlana bilən strategiya.",
        "article"),
    "bloq-vaxt-bolgusu.dc.html": (
        "bloq-vaxt-bolgusu.html",
        "İmtahan günü vaxtı necə bölməli: sual-vaxt düsturu | Keçdim",
        "Sual sayına görə vaxt bölgüsü, hansı suala nə qədər vaxt ayırmaq və "
        "ilişəndə nə etmək lazımdır.",
        "article"),
    "bloq-mentiq-taktika.dc.html": (
        "bloq-mentiq-taktika.html",
        "Məntiq bölməsində vaxt itirməmək: 3 sual tipi, 3 taktika | Keçdim",
        "Məntiq suallarının əsas tipləri və hər biri üçün ən sürətli həll yolu.",
        "article"),
    "bloq-miq-metodika.dc.html": (
        "bloq-miq-metodika.html",
        "Metodika sualları: kurikulumun 7 açar anlayışı | Keçdim",
        "MİQ və sertifikasiya imtahanlarının metodika bölməsində təkrarlanan "
        "kurikulum anlayışları.",
        "article"),
    "bloq-yol-nisanlari.dc.html": (
        "bloq-yol-nisanlari.html",
        "Yol nişanlarını yadda saxlamağın asan yolu: qruplarla öyrən | Keçdim",
        "Xəbərdarlıq, qadağan, məcburi və məlumatverici nişanlar — forma və rəngə "
        "görə qruplaşdıraraq yadda saxla.",
        "article"),
}

# ── link çevirmələri ────────────────────────────────────────────────────────
LINKS = {
    "Keçdim Landing.dc.html": "/",
    "Keçdim Bloq.dc.html": "/bloq",
    "https://kecdim.az/privacy": "/privacy",
    "https://kecdim.az/terms": "/terms",
}

RESPONSIVE = """
/* Dizayn masaüstü üçün sabit ölçülərlə qurulub; telefonda daralsın. */
@media (max-width:820px){
  [style*="padding:88px 32px"],[style*="padding:64px 32px"],[style*="padding:16px 32px"],
  [style*="padding:40px 32px"],[style*="padding:0 32px"]{padding-left:20px!important;padding-right:20px!important}
  [style*="font:800 58px"]{font-size:38px!important;line-height:1.12!important}
  [style*="font:800 44px"]{font-size:32px!important}
  [style*="font:800 36px"]{font-size:27px!important}
  [style*="font:800 34px"]{font-size:26px!important}
  [style*="font:800 32px"]{font-size:25px!important}
  [style*="min-width:380px"],[style*="min-width:340px"],[style*="min-width:320px"],
  [style*="min-width:300px"]{min-width:100%!important}
  [style*="padding:64px 48px"]{padding:40px 22px!important}
  [style*="padding:44px 44px 44px"]{padding:28px 22px!important}
}
@media (max-width:600px){
  nav a,[style*="gap:26px"]{gap:14px!important}
  [style*="width:340px"]{width:100%!important}
}
/* Klaviatura ilə gəzənlər üçün görünən fokus — dizaynda yox idi. */
a:focus-visible{outline:3px solid #16A34A;outline-offset:3px;border-radius:6px}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
"""

# ── Google Search Console doğrulaması ────────────────────────────────────────
# 🔴 KÖK SƏBƏB (03.09.2026): `kecdim.az` **GitHub Pages**-dən verilir
# (`server: GitHub.com`), Cloudflare bu host üçün yalnız DNS-dir (proxy=False).
# Yəni doğrulama faylını Cloudflare-ə qoymaq HEÇ NƏ etmir — Google onu
# `https://kecdim.az/...` ünvanında axtarır, oranı isə bu repo verir.
#
# İki üsuldan birini doldur, `build.py` hər ikisini avtomatik yerləşdirir və
# rebuild-də İTMİR (IndexNow açarı ilə eyni məntiq):
#   · GOOGLE_VERIFY_META — «HTML teqi» üsulundakı `content="..."` dəyəri
#   · GOOGLE_VERIFY_FILE — «HTML faylı» üsulundakı `googleXXXX.html` adı
# Boş qalsa heç nə əlavə olunmur.
GOOGLE_VERIFY_META = ""
GOOGLE_VERIFY_FILE = ""

FAVICON = (
    '<link rel="icon" href="/favicon.svg" type="image/svg+xml"><link rel="icon" href="/favicon-32.png" sizes="32x32" type="image/png"><link rel="apple-touch-icon" href="/apple-touch-icon.png">'
)


def convert(src_name: str) -> str:
    out_name, title, desc, kind = PAGES[src_name]
    raw = (SRC / src_name).read_text(encoding="utf-8")

    # 1) helmet məzmununu ayır, x-dc qabığını at
    helmet = ""
    m = re.search(r"<helmet>(.*?)</helmet>", raw, re.S)
    if m:
        helmet = m.group(1).strip()
        raw = raw.replace(m.group(0), "")
    body = re.search(r"<x-dc>(.*?)</x-dc>", raw, re.S)
    body = body.group(1).strip() if body else raw

    # 2) daxili linkləri çevir (uzun adlar əvvəl — qismən uyğunluq olmasın)
    for old, new in sorted(LINKS.items(), key=lambda kv: -len(kv[0])):
        body = body.replace(f'href="{old}"', f'href="{new}"')
        body = body.replace(f'href="{old}#', f'href="{new}#')
    body = re.sub(r'href="bloq-([a-z0-9-]+)\.dc\.html"', r'href="/bloq-\1"', body)
    # «/#yukle» kimi qalıqları düzəlt
    body = body.replace('href="/#', 'href="/#')

    # 3a) 🔴 Apple loqosu: dizaynda U+F8FF () işlədilib — bu, Apple-a məxsus
    #     şəxsi istifadə simvoludur və YALNIZ Apple cihazlarında görünür.
    #     Android/Windows brauzerlərində düymə boş qalırdı. SVG ilə əvəz olunur.
    # Dizaynda bu span BOŞ buraxılıb (Apple loqosu qoyulmayıb) — düymə «Yüklə /
    # App Store» yazısı ilə loqosuz görünürdü. Rəsmi Apple loqosu ora yerləşdirilir.
    body = body.replace(
        '<span style="font-size:22px"></span>',
        '<svg width="20" height="24" viewBox="0 0 384 512" fill="currentColor" aria-hidden="true">'
        '<path d="M318.7 268.7c-.2-36.7 16.4-64.4 50-84.8-18.8-26.9-47.2-41.7-84.7-44.6-35.5-2.8-74.3 20.7-88.5 20.7'
        '-15 0-49.4-19.7-76.4-19.7C63.3 141.2 4 184.8 4 273.5q0 39.3 14.4 81.2c12.8 36.7 59 126.7 107.2 125.2'
        '25.2-.6 43-17.9 75.8-17.9 31.8 0 48.3 17.9 76.4 17.9 48.6-.7 90.4-82.5 102.6-119.3-65.2-30.7-61.7-90-61.7-91.9zm-56.6-164.2'
        'c27.3-32.4 24.8-61.9 24-72.5-24.1 1.4-52 16.4-67.9 34.9-17.5 19.8-27.8 44.3-25.6 71.9 26.1 2 49.9-11.4 69.5-34.3z"/></svg>')
    # Google Play üçün rəsmi üçbucaq loqo (dizaynda sadə «▶» idi)
    body = body.replace(
        '<span style="font-size:20px">▶</span>',
        '<svg width="20" height="22" viewBox="0 0 512 512" aria-hidden="true">'
        '<path fill="#EA4335" d="M48 59.5v393c0 5.7 6.5 9.2 11.3 6.1l204.6-196.4-204.6-208.8C54.5 50.3 48 53.8 48 59.5z"/>'
        '<path fill="#FBBC04" d="M389.5 226.5l-79.7-45.7-89.4 85.4 89.4 85.8 79.7-45.7c22.4-12.8 22.4-67 0-79.8z"/>'
        '<path fill="#4285F4" d="M59.3 52.4l250.5 128.4-89.4 85.4z"/>'
        '<path fill="#34A853" d="M59.3 459.6l161.1-193.4 89.4 85.8z"/></svg>')

    # 3) 🔴 mağaza düymələri: dizaynda hamısı «#elaqe»yə gedirdi
    # Kampaniya adı görünmə sırasına görə verilir (hero → cta → ...).
    _seen = {"apple": 0, "play": 0}

    def _camp(store):
        i = _seen[store]
        _seen[store] += 1
        return STORE_CAMPAIGNS[i] if i < len(STORE_CAMPAIGNS) else f"site_{i + 1}"

    body = re.sub(
        r'href="#elaqe"((?:(?!</a>).)*?App Store)',
        lambda mm: f'href="{html.escape(store_url("apple", _camp("apple")), quote=False)}" '
                   f'target="_blank" rel="noopener"{mm.group(1)}',
        body, flags=re.S)
    body = re.sub(
        r'href="#elaqe"((?:(?!</a>).)*?Google Play)',
        lambda mm: f'href="{html.escape(store_url("play", _camp("play")), quote=False)}" '
                   f'target="_blank" rel="noopener"{mm.group(1)}',
        body, flags=re.S)

    canonical = SITE + clean_path(out_name)
    ld = ""
    if kind == "article":
        ld = (
            '<script type="application/ld+json">'
            '{"@context":"https://schema.org","@type":"Article",'
            f'"headline":{html.escape(title.split(" | ")[0])!r},'.replace("'", '"')
            + f'"description":"{desc}","inLanguage":"az-AZ",'
            f'"mainEntityOfPage":"{canonical}",'
            '"publisher":{"@type":"Organization","name":"Protech LLC",'
            '"url":"https://pro-tech.az"}}</script>'
        )
    else:
        ld = (
            '<script type="application/ld+json">'
            '{"@context":"https://schema.org","@type":"MobileApplication",'
            '"name":"Keçdim","applicationCategory":"EducationalApplication",'
            '"operatingSystem":"iOS, Android","inLanguage":"az-AZ",'
            f'"description":"{desc}",'
            f'"downloadUrl":["{APP_STORE}","{PLAY_STORE}"],'
            '"offers":{"@type":"Offer","price":"0","priceCurrency":"AZN"},'
            '"publisher":{"@type":"Organization","name":"Protech LLC",'
            '"url":"https://pro-tech.az"}}</script>'
        )

    ga = ""
    if GA_ID:
        # Async gtag.js. GA4-də IP anonimləşdirmə standartdır; əlavə olaraq
        # reklam siqnalları söndürülür — sayt yalnız auditoriya ölçür.
        ga = (f'<script async src="https://www.googletagmanager.com/gtag/js?id={GA_ID}"></script>'
              '<script>window.dataLayer=window.dataLayer||[];'
              'function gtag(){dataLayer.push(arguments)}gtag("js",new Date());'
              f'gtag("config","{GA_ID}",{{"anonymize_ip":true,"allow_google_signals":false}});</script>'
              # App-a keçid ölçülür: bloq → «Yüklə» və ya mağaza linki.
              # Bunsuz «CTR → APP» sütunu heç vaxt real ola bilməz.
              + CLICK_JS)

    head = f"""<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{canonical}">
<meta name="theme-color" content="#16A34A">
{FAVICON}
<meta property="og:type" content="{kind}">
<meta property="og:site_name" content="Keçdim">
<meta property="og:locale" content="az_AZ">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{canonical}">
{_gverify()}<meta property="og:image" content="https://kecdim.az/og-image.png">
<meta property="og:image:width" content="1024">
<meta property="og:image:height" content="500">
<meta property="og:image:alt" content="Keçdim — imtahan hazırlığı tətbiqi">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="https://kecdim.az/og-image.png">
{helmet}
<style>{RESPONSIVE}</style>
{ga}
{ld}"""

    return f"""<!DOCTYPE html>
<html lang="az">
<head>
{head}
</head>
<body>
{body}
</body>
</html>
"""



# ── YENİ BLOQ YAZILARI ──────────────────────────────────────────────────────
# 🔴 Bunlar dizayn ixracında YOXDUR — burada yaradılır. Şablon (nav + footer)
# mövcud dizayn faylından hərfi götürülür ki, görünüş birəbir eyni olsun.
#
# 🔴 MƏZMUN QAYDASI: hər rəqəm və sitat RƏSMİ mənbədən yoxlanılıb.
#   • MİQ bal/keçid qaydası — miq.edu.az/faq (22.08.2026-da oxundu)
#   • Sürət hədləri — «Yol hərəkəti haqqında» AR Qanunu 517-IQ, Maddə 50
#     (azstand.gov.az-dan PDF endirilib, mətn hərfi köçürülüb)
# Yoxlanmamış rəqəm YAZILMIR.

def _card(inner: str) -> str:
    return ('<div style="background:#F6F8F5;border:1px solid #E2E8E1;border-radius:14px;'
            'padding:18px 22px;margin-top:22px;font:400 15px/1.75 Inter;color:#3C453F">'
            + inner + "</div>")


def _row(a: str, b: str) -> str:
    return ('<div style="display:flex;justify-content:space-between;gap:16px;padding:9px 0;'
            'border-bottom:1px solid #EEF0EC"><span>' + a
            + '</span><b style="font-family:Manrope;white-space:nowrap">' + b + "</b></div>")


NEW_POSTS = [
    dict(
        slug="miq-kecid-bali", cat="MİQ", cat_color="#4F46E5", read="5 dəq", date="22 avqust 2026",
        emoji="🎯", tint="rgba(79,70,229,.10)", date_short="22 avqust",
        short="Ümumi 40 bal kifayət etmir — ixtisas 34, metodika 6. Nümunələrlə izah.",
        title="MİQ-də keçid balı: üç şərtin hamısı ödənməlidir",
        desc="Müəllimlərin işə qəbulu imtahanında ümumi 40 bal kifayət etmir — ixtisas və "
             "metodika üzrə ayrıca minimumlar da var. Rəsmi qayda və hesablama nümunələri.",
        body=(
            "<p>MİQ-in bal sistemi çoxlarının düşündüyündən sərtdir. «40 bal topladım, keçdim» "
            "fikri <b>yanlışdır</b> — rəsmi qaydada üç şərt var və üçü də eyni anda ödənməlidir.</p>"
            + _card(
                "<b>Rəsmi qayda (miq.edu.az):</b><br>«ümumtəhsil proqramı üzrə minimun <b>34 bal</b> "
                "və tədris metodikası üzrə minimum <b>6 bal</b> olmaqla, ümumi <b>40 bal</b> və daha "
                "yüksək nəticə göstərən namizədlər vakant yerlərin seçiminə buraxılır.»")
            + "<h3 style=\"font:800 20px Manrope,sans-serif;margin:32px 0 10px\">İmtahanın quruluşu</h3>"
            + _row("İxtisas (fənn) sualları", "40 sual × 2 bal = 80")
            + _row("Tədris metodikası və təlim strategiyaları", "20 sual × 1 bal = 20")
            + _row("Maksimum bal", "100")
            + _row("Müddət", "150 dəqiqə")
            + _row("Səhv cavab — ixtisas", "−0,5 bal")
            + _row("Səhv cavab — metodika", "−0,25 bal")
            + "<h3 style=\"font:800 20px Manrope,sans-serif;margin:32px 0 10px\">İki nümunə</h3>"
            + "<p><b>Keçir.</b> İxtisasda 22 düz, 18 səhv → 2×22 − 0,5×18 = <b>35 bal</b> (≥34 ✓). "
              "Metodikada 9 düz, 11 səhv → 9 − 0,25×11 = <b>6,25 bal</b> (≥6 ✓). "
              "Ümumi 41,25 (≥40 ✓). Hər üç şərt ödənir.</p>"
            + "<p><b>Keçmir.</b> İxtisasda yenə 35 bal, metodikada isə 8 düz, 12 səhv → "
              "8 − 0,25×12 = <b>5 bal</b>. Ümumi <b>40,0</b> — ümumi hədd ödənir, amma metodika "
              "6-dan aşağıdır. Namizəd keçmir.</p>"
            + "<p>Yəni ixtisası mükəmməl bilib metodikanı saymamaq riskli strategiyadır: "
              "cəmi bir neçə metodika sualı bütün nəticəni ləğv edə bilər.</p>"),
    ),
    dict(
        slug="miq-menfi-bal", cat="MİQ", cat_color="#4F46E5", read="4 dəq", date="22 avqust 2026",
        emoji="➖", tint="rgba(79,70,229,.10)", date_short="22 avqust",
        short="Təsadüfi təxmin sıfır gətirir, bir variantı silsən müsbətə keçir. Hesablama.",
        title="Mənfi bal: təxmin etmək nə vaxt sərfəlidir?",
        desc="MİQ-də səhv cavab bal aparır, boş buraxmaq isə aparmır. Riyazi olaraq hansı "
             "halda təxmin etmək sərfəlidir — sadə hesablama.",
        body=(
            "<p>MİQ-də cavabsız qoyulan sual <b>bal aparmır</b>, səhv cavab isə aparır: "
            "ixtisasda −0,5, metodikada −0,25. Onda sual yaranır — bilmirsənsə boş qoymaq, "
            "yoxsa təxmin etmək?</p>"
            + "<h3 style=\"font:800 20px Manrope,sans-serif;margin:32px 0 10px\">Tam təsadüfi seçim</h3>"
            + "<p>İxtisas sualında 5 variant var. Təsadüfi seçsən, orta gözlənilən bal:</p>"
            + _card("(1/5) × (+2) + (4/5) × (−0,5) = 0,4 − 0,4 = <b>0</b>")
            + "<p>Yəni tam təsadüfi təxmin nə qazandırır, nə itirir — <b>sıfır</b>. Sistem məhz belə "
              "qurulub, təsadüfi doldurmağın mənası yoxdur.</p>"
            + "<h3 style=\"font:800 20px Manrope,sans-serif;margin:32px 0 10px\">Bir variantı ata bilirsənsə</h3>"
            + _card("(1/4) × (+2) + (3/4) × (−0,5) = 0,5 − 0,375 = <b>+0,125</b>")
            + "<p>Artıq müsbətdir. İki variantı atsan gözlənilən bal +0,33-ə qalxır. "
              "<b>Nəticə:</b> heç bir fikrin yoxdursa boş qoy; bircə variantı belə əminliklə "
              "silə bilirsənsə — cavabla.</p>"
            + "<p>Metodika suallarında rəqəmlər kiçikdir (1 bal / −0,25), amma nisbət eynidir: "
              "təsadüfi seçim sıfır, eliminasiya ilə müsbət.</p>"
            + "<p>Praktik məsləhət: sualı oxuyanda dərhal açıq-aşkar yanlış variantları sil. "
              "Bu vərdiş həm vaxt qazandırır, həm də təxminləri sərfəli edir.</p>"),
    ),
    dict(
        slug="surucululuk-suret-hedleri", cat="SÜRÜCÜLÜK", cat_color="#16A34A", read="4 dəq",
        emoji="🚗", tint="rgba(22,163,74,.10)", date_short="22 avqust",
        short="60, 90, 110, 70, 50, 20 — hansı hal üçün hansı rəqəm. Qanunun tam cədvəli.",
        date="22 avqust 2026",
        title="Sürət hədləri: imtahanda ən çox qarışdırılan rəqəmlər",
        desc="Yaşayış məntəqəsində, avtomagistralda, qoşqu ilə, banında adam daşıyanda — "
             "«Yol hərəkəti haqqında» Qanunun tam sürət cədvəli.",
        body=(
            "<p>Sürücülük imtahanında sürətlə bağlı suallar demək olar həmişə olur və rəqəmlər "
            "bir-birinə oxşadığı üçün asanlıqla qarışır. Aşağıdakı cədvəl «Yol hərəkəti haqqında» "
            "Azərbaycan Respublikası Qanununun (517-IQ) <b>50-ci maddəsinə</b> əsaslanır.</p>"
            + "<h3 style=\"font:800 20px Manrope,sans-serif;margin:32px 0 10px\">Yaşayış məntəqəsində</h3>"
            + _row("Ümumi hədd", "60 km/saat")
            + _row("Səlahiyyətli orqan artıra bilər, amma maksimum", "90 km/saat")
            + _row("Yaşayış zonası və həyət ərazisi", "20 km/saat")
            + "<h3 style=\"font:800 20px Manrope,sans-serif;margin:32px 0 10px\">Yaşayış məntəqəsindən kənarda</h3>"
            + _row("Minik avtomobili · yük avtomobili ≤3,5 t — avtomagistral", "110 km/saat")
            + _row("Minik avtomobili · yük avtomobili ≤3,5 t — digər yollar", "90 km/saat")
            + _row("Şəhərlərarası və kiçik avtobuslar, motosikletlər — bütün yollar", "90 km/saat")
            + _row("Digər avtobuslar · qoşqulu minik · yük >3,5 t — avtomagistral", "90 km/saat")
            + _row("Digər avtobuslar · qoşqulu minik · yük >3,5 t — digər yollar", "70 km/saat")
            + _row("Banında adam daşıyan yük avtomobili", "50 km/saat")
            + _row("Yedəyində mexaniki nəqliyyat vasitəsi aparan", "50 km/saat")
            + _card("<b>Yadda saxlamağın asan yolu:</b> «böyük və ya yüklü» olan hər şey bir pillə "
                    "aşağı gedir. Minik 110 → böyük avtobus/ağır yük 90 → onlar adi yolda 70 → "
                    "adam daşıyan ban və yedək 50.")
            + "<p>Diqqət: bunlar <b>yuxarı hədlərdir</b>. Qanun eyni maddədə sürücünün yol və "
              "hava şəraitini nəzərə almasını da tələb edir — buzlu yolda 90 km/saat qanuni hədd "
              "daxilində olsa da, qayda pozuntusudur.</p>"),
    ),
    dict(
        slug="dq-test-merhelesi", cat="DÖVLƏT QULLUĞU", cat_color="#0D9488", read="4 dəq",
        emoji="🏛", tint="rgba(13,148,136,.10)", date_short="22 avqust",
        short="100 sual, 3 saat, alt-qruplar — və uzun imtahanda diqqəti saxlamağın yolu.",
        date="22 avqust 2026",
        title="Dövlət Qulluğu test mərhələsi: 100 sual, 3 saat",
        desc="Test imtahanının müddəti, sual sayı və vəzifə alt-qrupları — namizədin "
             "bilməli olduğu əsas parametrlər.",
        body=(
            "<p>Dövlət qulluğuna qəbulun test mərhələsi bir çox namizədin gözlədiyindən "
            "uzundur və bu, hazırlıq strategiyasını dəyişir.</p>"
            + _row("Sual sayı", "100")
            + _row("Müddət", "3 saat (180 dəqiqə)")
            + _row("Bir suala düşən orta vaxt", "≈1 dəqiqə 48 saniyə")
            + _card("<b>Mənbə:</b> DİM «Namizədin yaddaş kitabçası» (08.05.2025) — «İmtahan "
                    "müddəti 3 saatdır».")
            + "<h3 style=\"font:800 20px Manrope,sans-serif;margin:32px 0 10px\">Vəzifə alt-qrupları</h3>"
            + "<p>Müsabiqə vahid deyil — vəzifələr alt-qruplara bölünür: <b>AB, AC, BA, BB</b>. "
              "Alt-qrup həm tələb olunan təhsil və staj səviyyəsini, həm də seçə biləcəyin "
              "vakansiyaları müəyyən edir. Ərizə verməzdən əvvəl hansı alt-qrupa aid olduğunu "
              "dəqiqləşdir — sonradan dəyişmək mümkün olmur.</p>"
            + "<h3 style=\"font:800 20px Manrope,sans-serif;margin:32px 0 10px\">3 saat niyə vacibdir</h3>"
            + "<p>Uzun imtahanda əsas risk bilik deyil, <b>diqqətin düşməsi</b>dir. İkinci saatın "
              "sonunda səhv sayı artır. Ona görə hazırlıqda 20-30 suallıq qısa məşqlərdən əlavə "
              "ən azı bir neçə <b>tam formatda</b> sınaq keçmək lazımdır — orqanizm 3 saatlıq "
              "diqqətə öyrəşməlidir.</p>"
            + "<p>Praktik qayda: hər 30 sualdan sonra 20-30 saniyəlik fasilə ver — gözlərini "
              "ekrandan ayır, nəfəsini bərpa et. Bu, itirilən vaxtdan qat-qat çox bal qazandırır.</p>"),
    ),
]


def _chrome():
    """NAV və FOOTER bloklarını mövcud dizayn faylından HƏRFİ götür —
    yeni yazılar köhnələrdən bir piksel də fərqlənməsin."""
    raw = (SRC / "bloq-5-verdis.dc.html").read_text(encoding="utf-8")
    body = re.search(r"<x-dc>(.*?)</x-dc>", raw, re.S).group(1)
    nav = body[body.index("<!-- NAV"):body.index("<!-- M4")]
    foot = body[body.index("<!-- FOOTER"):]
    return nav, foot


def build_new_posts():
    nav, foot = _chrome()
    made = []
    for post in NEW_POSTS:
        art = (
            '<div style="max-width:1120px;margin:0 auto;padding:48px 32px 0">'
            '<div style="background:#FFFFFF;border-radius:24px;box-shadow:0 2px 16px rgba(28,35,33,.07);padding:56px 0">'
            '<div style="max-width:680px;margin:0 auto;padding:0 32px">'
            f'<span style="font:600 12px Inter;color:{post["cat_color"]};letter-spacing:.5px">{post["cat"]}</span>'
            f'<div style="font:800 34px/1.25 Manrope,sans-serif;margin-top:14px;letter-spacing:-.5px;text-wrap:pretty">{post["title"]}</div>'
            '<div style="display:flex;align-items:center;gap:12px;margin-top:18px;font:500 13px Inter;color:#6B7671">'
            '<span style="width:34px;height:34px;border-radius:50%;background:rgba(22,163,74,.10);display:flex;'
            'align-items:center;justify-content:center;font:800 14px Manrope,sans-serif;color:#16A34A">K</span>'
            f'<span>Keçdim komandası</span><span>·</span><span>{post["read"]} oxu</span><span>·</span><span>{post["date"]}</span></div>'
            f'<div style="font:400 16px/1.9 Inter;color:#3C453F;margin-top:28px">{post["body"]}</div>'
            '<div style="background:radial-gradient(130% 160% at 20% 15%,#1FB25A 0%,#16A34A 62%,#149244 100%);'
            'border-radius:18px;padding:28px 32px;margin-top:36px;display:flex;align-items:center;gap:20px;flex-wrap:wrap">'
            '<div style="flex:1;min-width:240px"><div style="font:800 19px Manrope,sans-serif;color:#FFFFFF">'
            'Bu qaydaları Keçdim özü tətbiq edir</div>'
            '<div style="font:400 13px Inter;color:rgba(255,255,255,.85);margin-top:4px">'
            'Real format, rəsmi bal hesablanması, izahlı suallar.</div></div>'
            '<a href="/#yukle" style="padding:13px 26px;background:#FFFFFF;border-radius:12px;'
            'font:600 14px Inter;color:#15803D;flex:none">Tətbiqi yüklə</a></div>'
            "</div></div></div>")
        inner = nav + '<div style="max-width:1120px;margin:0 auto;padding:28px 32px 0">' \
                '<a href="/bloq" style="font:600 14px Inter,sans-serif;color:#16A34A">' \
                "‹ Bütün məqalələr</a></div>" + art + foot
        for old, new in sorted(LINKS.items(), key=lambda kv: -len(kv[0])):
            inner = inner.replace(f'href="{old}"', f'href="{new}"').replace(f'href="{old}#', f'href="{new}#')
        inner = re.sub(r'href="bloq-([a-z0-9-]+)\.dc\.html"', r'href="/bloq-\1"', inner)

        out = f"bloq-{post['slug']}.html"
        canonical = SITE + "/" + out
        ga_tag = ""
        if GA_ID:
            ga_tag = (f'<script async src="https://www.googletagmanager.com/gtag/js?id={GA_ID}"></script>'
                      '<script>window.dataLayer=window.dataLayer||[];'
                      'function gtag(){dataLayer.push(arguments)}gtag("js",new Date());'
                      f'gtag("config","{GA_ID}",{{"anonymize_ip":true,"allow_google_signals":false}});</script>'
              # App-a keçid ölçülür: bloq → «Yüklə» və ya mağaza linki.
              # Bunsuz «CTR → APP» sütunu heç vaxt real ola bilməz.
              + CLICK_JS)
        head = f"""<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{post['title']} | Keçdim</title>
<meta name="description" content="{post['desc']}">
<link rel="canonical" href="{canonical}">
<meta name="theme-color" content="#16A34A">
{FAVICON}
<meta property="og:type" content="article">
<meta property="og:site_name" content="Keçdim">
<meta property="og:locale" content="az_AZ">
<meta property="og:title" content="{post['title']}">
<meta property="og:description" content="{post['desc']}">
<meta property="og:url" content="{canonical}">
{_gverify()}<meta property="og:image" content="https://kecdim.az/og-image.png">
<meta property="og:image:width" content="1024">
<meta property="og:image:height" content="500">
<meta property="og:image:alt" content="Keçdim — imtahan hazırlığı tətbiqi">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="https://kecdim.az/og-image.png">
<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@700;800&family=Inter:wght@400;500;600&family=Archivo:wght@600;700&family=IBM+Plex+Mono:wght@400;500&display=swap" rel="stylesheet">
<style>body{{margin:0;background:#FAFAF7;font-family:Inter,system-ui,sans-serif;color:#1C2321}}
a{{color:#16A34A;text-decoration:none}}a:hover{{color:#15803D}}html{{scroll-behavior:smooth}}
h3{{color:#1C2321}}p{{margin:0 0 14px}}{RESPONSIVE}</style>
{ga_tag}
<script type="application/ld+json">{{"@context":"https://schema.org","@type":"Article",
"headline":"{post['title']}","description":"{post['desc']}","inLanguage":"az-AZ",
"datePublished":"2026-08-22","mainEntityOfPage":"{canonical}",
"publisher":{{"@type":"Organization","name":"Protech LLC","url":"https://pro-tech.az"}}}}</script>"""
        (OUT / out).write_text(
            f"<!DOCTYPE html>\n<html lang=\"az\">\n<head>\n{head}\n</head>\n<body>\n{inner}\n</body>\n</html>\n",
            encoding="utf-8")
        made.append(out)
    return made



def inject_related():
    """Hər bloq yazısının sonuna «Oxşar yazılar» bloku qoyur.

    🔴 Niyə: 03.09 ölçməsi göstərdi ki, bloq səhifələrinin GA4-də baxışı SIFIRDIR.
    Səbəblərdən biri struktur idi — hər yazı dalan idi: nə bir-birinə keçid, nə də
    siyahıya qayıdış vardı. Daxili keçid həm Google-un dərinliyə enməsini, həm də
    oxucunun ikinci yazıya keçməsini asanlaşdırır.

    Blok mövcud səhifələrdən qurulur (başlıq <title>-dan oxunur) — əl ilə siyahı
    saxlanmır, yəni yeni yazı əlavə olunanda özü qoşulur.
    """
    import re as _re
    pages = sorted(OUT.glob("bloq-*.html"))
    meta = {}
    for f in pages:
        html = f.read_text(encoding="utf-8")
        m = _re.search(r"<title>(.*?)(?:\s*\|\s*Keçdim)?</title>", html, _re.S)
        meta[f.name] = (m.group(1).strip() if m else f.stem)
    names = list(meta)
    done = 0
    for i, name in enumerate(names):
        f = OUT / name
        html = f.read_text(encoding="utf-8")
        if "kd-related" in html:                      # təkrar qoşma
            html = _re.sub(r'<section class="kd-related".*?</section>', "", html, flags=_re.S)
        picks = [names[(i + k) % len(names)] for k in (1, 2, 3)][: max(0, min(3, len(names) - 1))]
        if not picks:
            continue
        cards = "".join(
            f'<a href="/{n}" style="display:block;padding:14px 16px;border:1px solid #E4E8E2;'
            f'border-radius:14px;background:#FFF;color:#1C2321;font:600 14px Inter,sans-serif;'
            f'line-height:1.45">{meta[n]}</a>' for n in picks)
        block = (
            '<section class="kd-related" style="max-width:760px;margin:8px auto 40px;padding:0 20px">'
            '<div style="font:700 15px Manrope,sans-serif;margin:0 0 12px">Oxşar yazılar</div>'
            f'<div style="display:grid;gap:10px">{cards}</div>'
            '<div style="margin-top:14px;font:500 13px Inter,sans-serif">'
            '<a href="/bloq">← Bütün yazılar</a> · <a href="/#yukle">Keçdim-i yüklə</a></div>'
            '</section>')
        html = html.replace("</body>", block + "\n</body>")
        f.write_text(html, encoding="utf-8")
        done += 1
    return done


def inject_index_cards():
    """Yeni yazıları bloq siyahısına əlavə et — yetim səhifə qalmasın.
    Markup mövcud kartlardan hərfi kopyalanır (yalnız məzmun dəyişir)."""
    f = OUT / "bloq.html"
    s = f.read_text(encoding="utf-8")

    cards, rows = "", ""
    for p in NEW_POSTS:
        cards += (
            f'<a href="/bloq-{p["slug"]}" style="background:#FFFFFF;border-radius:20px;'
            'overflow:hidden;box-shadow:0 2px 12px rgba(28,35,33,.06);color:#1C2321;'
            'display:flex;flex-direction:column">\n'
            f'<div style="height:150px;background:{p["tint"]};display:flex;align-items:center;'
            f'justify-content:center;font-size:44px">{p["emoji"]}</div>\n'
            '<div style="padding:22px 24px 24px;display:flex;flex-direction:column;gap:10px;flex:1">\n'
            f'<span style="font:600 11px Inter;color:{p["cat_color"]};letter-spacing:.5px">{p["cat"]}</span>\n'
            f'<div style="font:800 18px/1.35 Manrope,sans-serif;text-wrap:pretty">{p["title"]}</div>\n'
            f'<div style="font:400 13px/1.6 Inter;color:#6B7671">{p["short"]}</div>\n'
            f'<div style="font:500 12px Inter;color:#9AA49D;margin-top:auto">{p["read"]} oxu · {p["date_short"]}</div>\n'
            "</div>\n</a>\n")
        rows += (
            f'<a href="/bloq-{p["slug"]}" style="display:flex;align-items:center;gap:18px;'
            'padding:18px 0;border-bottom:1px solid #F0F2EE;color:#1C2321">\n'
            f'<span style="width:118px;flex:none;font:600 10.5px Inter,sans-serif;color:{p["cat_color"]};'
            f'letter-spacing:.5px">{p["cat"]}</span>\n'
            f'<span style="flex:1;font:600 15px/1.4 Inter,sans-serif">{p["title"]}</span>\n'
            f'<span style="font:400 12px Inter,sans-serif;color:#9AA49D;flex:none">{p["read"]} · {p["date"]}</span>\n'
            '<span style="color:#16A34A;font:600 15px Inter,sans-serif;flex:none">→</span>\n</a>\n')

    grid = '<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:20px">\n'
    if grid not in s:
        raise SystemExit("🔴 bloq.html: grid konteyneri tapılmadı — inject dayandırıldı")
    s = s.replace(grid, grid + cards, 1)

    lst = '<div style="background:#FFFFFF;border-radius:20px;box-shadow:0 2px 12px rgba(28,35,33,.06);margin-top:20px;padding:6px 28px">\n'
    if lst not in s:
        raise SystemExit("🔴 bloq.html: «Bütün məqalələr» konteyneri tapılmadı")
    s = s.replace(lst, lst + rows, 1)

    f.write_text(s, encoding="utf-8")
    return len(NEW_POSTS)



def fix_pricing():
    """🔴 Dizayn maketindəki qiymətlər SAXTA idi (08.09.2026).

    Landing-in `#qiymet` bölməsi dizayndan olduğu kimi gəlir, dizaynda isə
    uydurma rəqəm və vədlər var idi: aylıq 6.99 ₼ (real 5.99), illik 29.99 ₼
    (real 35.99), «AI izahlar» (belə funksiya yoxdur), «4 imtahan» (əslində 6),
    «3 gün pulsuz» (trial yoxdur). Admin panelindəki 20 saxta rəqəmlə eyni sinif.

    Həqiqət mənbəyi — canlı `plus_plans` cədvəli və `app_config.plus_features` /
    `free_features`. Qiymət dəyişəndə AŞAĞIDAKI cütləri yenilə; mənbə dizayn
    yenidən ixrac olunsa da bu funksiya düzəlişi təkrar tətbiq edir.

    🔑 Hər əvəzləmə yoxlanır: gözlənilən mətn tapılmasa xəbərdarlıq verilir —
    səssiz «heç nə etmədim» halı olmasın.
    """
    f = OUT / "index.html"
    if not f.exists():
        return 0
    t = f.read_text(encoding="utf-8")
    pairs = [
        # (dizayndakı saxta mətn, real dəyər)
        ("<span>Aylıq</span><b style=\"font-family:Manrope\">6.99 ₼</b>",
         "<span>1 ay</span><b style=\"font-family:Manrope\">5.99 ₼</b>"),
        ("<span>İllik</span><b style=\"font-family:Manrope\">29.99 ₼</b>",
         "<span>1 il</span><b style=\"font-family:Manrope\">33.99 ₼</b>"),
        ("<span>✓ Limitsiz sual və sınaq</span><span>✓ AI izahlar + təhlil</span>"
         "<span>✓ Fərdi plan + 4 imtahan</span><span>✓ Reklamsız · 3 gün pulsuz</span>",
         "<span>✓ Bütün imtahanlarda limitsiz tam sınaq</span>"
         "<span>✓ Bölmə üzrə detallı hesabat — hansı mövzuda zəifsən</span>"
         "<span>✓ Sınaq tarixçəsinin tam arxivi</span>"
         "<span>✓ Reklamsız istifadə</span>"),
        ("<span>✓ Gündəlik sual limiti</span><span>✓ 1 sınaq imtahanı / gün</span>"
         "<span>✓ Əsas statistika</span><span>✓ Qeydiyyatsız istifadə</span>",
         "<span>✓ Səhvlərin təkrarı — həmişə limitsiz</span>"
         "<span>✓ Gündəlik pulsuz sual limiti</span>"
         "<span>✓ İmtahan təqvimi və xatırlatmalar</span>"
         "<span>✓ Yol nişanları kataloqu</span>"),
        # «Pulsuz sına» ölü düymə idi: trial yoxdur, satınalma bağlıdır.
        (">Pulsuz sına</a>", ">Tətbiqi yüklə</a>"),
        # 17.09.2026: Kapital Bank production terminalı açıldı — «Satınalma hazırlanır»
        # bloku satış blokuna çevrildi (saytdan kartla alış, /plus.html).
        ("<div style=\"font:600 14px Inter;color:#1C2321\">Satınalma hazırlanır</div>\n"
         "<div style=\"font:400 13px/1.7 Inter;color:#6B7671;margin-top:6px\">Keçdim+ abunəliyi hələ satışa açılmayıb — "
         "bu müddətdə bütün funksiyalar pulsuzdur. Açılandan sonra ödəniş App Store, Google Play və bank kartı "
         "(Visa / Mastercard) ilə mümkün olacaq. Qiymətlər Azərbaycan manatı (₼) ilədir, ƏDV daxildir.</div>",
         "<div style=\"font:600 14px Inter;color:#1C2321\">Keçdim+ necə alınır?</div>\n"
         + PLUS_HOWTO_HTML + "\n"
         "<a href=\"/plus\" style=\"display:inline-flex;align-items:center;justify-content:center;height:44px;"
         "padding:0 22px;background:#16A34A;border-radius:12px;font:600 14px Inter;color:#FFFFFF;margin-top:14px\">Keçdim+ al</a>"),
    ]
    n = 0
    for old, new in pairs:
        if old in t:
            t = t.replace(old, new)
            n += 1
        elif new not in t:
            print(f"   ⚠️  qiymət blokunda gözlənilən mətn tapılmadı: {old[:60]}…")
    f.write_text(t, encoding="utf-8")
    return n


# «Keçdim+ necə alınır?» mətni — 03.11.2026 qərarı: saytda kartla BİRDƏFƏLİK paket,
# tətbiqdə App Store / Google Play abunəsi (avtomatik yenilənir).
PLUS_HOWTO_HTML = (
    "<div style=\"font:400 13px/1.7 Inter;color:#6B7671;margin-top:6px\"><b>Saytda</b> — bank kartı (Visa / Mastercard) "
    "ilə birdəfəlik paket: ödəniş Kapital Bank üzərindən keçir, avtomatik yenilənmir. Tətbiqdəki e-poçtunla daxil ol "
    "(hesabın yoxdursa, yaranacaq), paketi seç, ödə — tətbiqdə eyni e-poçtla girəndə Keçdim+ avtomatik görünür. "
    "<b>Tətbiqdə</b> — App Store / Google Play: avtomatik yenilənən abunə (mağaza hesabından idarə və ləğv olunur) "
    "və ya imtahana qədər birdəfəlik paket (avtomatik yenilənmir). "
    "Saytda qiymətlər Azərbaycan manatı (₼) ilədir, ƏDV daxildir.</div>")

# Sabit məzmun düzəlişləri — həqiqət mənbəyi canlı baza (03.11.2026 ölçüldü):
#   exam_rules(driving): mock_total_questions=10, mock_duration_sec=900, max_mistakes=1
#   exam_rules(masters): 95 sual, 12600 s; questions.qtype aktivlərdə YALNIZ 'single'
#     (esse/açıq sual YOXDUR, «AI qiymətləndirmə» funksiyası da yoxdur)
#   exam_rules(miq): 60 sual, 9000 s, bölmələr miq_specialty(40×2, min 34) +
#     miq_pedagogy(20×1, min 6), pass_score 40 — «məntiq» bölməsi YOXDUR
#   aktiv imtahanlarda aktiv sual: 6580 (canlı DB, 16.12.2026; hamısı 6635) → aşağı yuvarlaq «6 500+»
#   17.12.2026: aktiv imtahanlarda 7 689 (hamısı 7 744) → «7 500+»; imtahan bankları 10-a aşağı yuvarlaq
#     (sorğu: questions⋈topics⋈subjects⋈exams, status='active', t.is_active, e.is_active)
#   offline hamı üçündür — Plus üstünlüyü DEYİL (yalnız «Reklamsız» Plus-dadır).
# Sual sayı dəyişəndə QUESTIONS_LABEL-i yenilə (aşağı yuvarlaq, uydurma yox).
QUESTIONS_LABEL = "7 500+"   # 17.12.2026 canlı DB: aktiv imtahanlarda 7 689

FACT_PAIRS = [
    ("20 sual · 20 dəqiqə · keçid 17. Yol nişanları, üstünlük, manevr, cərimələr.",
     "10 sual · 15 dəqiqə · ən çox 1 səhv. Yol nişanları, üstünlük, manevr, cərimələr."),
    ("Məntiq, informatika və xarici dil. Esse tapşırığı və AI qiymətləndirmə ilə.",
     "95 sual · 3 saat 30 dəqiqə. Məntiq, informatika və xarici dil üzrə qapalı test sualları."),
    ("İxtisas + metodika + məntiq. İxtisasına görə sual bazası, müsahibə həddi şkalası.",
     "60 sual · 150 dəqiqə. İxtisas + tədris metodikası, ixtisasına görə sual bazası; keçid 40 bal."),
    ('<div style="font:800 26px Manrope,sans-serif;color:#FFFFFF">2000+</div>',
     f'<div style="font:800 26px Manrope,sans-serif;color:#FFFFFF">{QUESTIONS_LABEL}</div>'),
    ("hazırlaş: 2200+ izahlı sual", f"hazırlaş: {QUESTIONS_LABEL} sual"),
    # Telefon maketi: «Günün sınağı» DYP formatındadır (10 sual)
    (">20 sual · real format<", ">10 sual · real format<"),
    (">12/20 →<", ">6/10 →<"),
    # 17.09 çıxışından qalan köhnə dəyərlər (fix_pricing-in əvvəlki «yeni» mətni)
    ("<span>✓ Reklamsız və offline istifadə</span>", "<span>✓ Reklamsız istifadə</span>"),
    ("<div style=\"font:400 13px/1.7 Inter;color:#6B7671;margin-top:6px\">Abunəlik saytdan bank kartı (Visa / Mastercard) "
     "ilə alınır — ödəniş Kapital Bank üzərindən keçir. Tətbiqdəki hesabınla daxil ol, paketi seç, ödə: Keçdim+ həmin "
     "hesabda dərhal açılır. Qiymətlər Azərbaycan manatı (₼) ilədir, ƏDV daxildir.</div>",
     PLUS_HOWTO_HTML),
]


def fix_facts():
    """Ana səhifədəki fakt səhvlərini canlı bazaya uyğunlaşdırır (bax FACT_PAIRS).
    İdempotentdir; gözlənilən mətn tapılmasa (və yeni mətn də yoxdursa) xəbərdarlıq."""
    f = OUT / "index.html"
    t = f.read_text(encoding="utf-8")
    n = 0
    for old, new in FACT_PAIRS:
        if old in t:
            t = t.replace(old, new)
            n += 1
        elif new not in t:
            print(f"   ⚠️  fakt düzəlişi: gözlənilən mətn tapılmadı: {old[:70]}…")
    f.write_text(t, encoding="utf-8")
    return n


# ── Mobil başlıq ────────────────────────────────────────────────────────────
# 🔴 03.11.2026: 360–390 px-də loqo «Keç/dim» iki sətrə bölünürdü və «Bloq» linki
# kəsilirdi — nav-da 5 link + düymə dar ekrana sığmırdı. Dizayn sabit enlidir,
# ona görə qayda bütün səhifələrə ayrıca <style id="kd-mobile"> bloku kimi
# yazılır (təkrar işlədiləndə əvəzlənir, ikiqat düşmür).
MOBILE_CSS = """
/* loqo heç vaxt bölünmür (yalnız NAV-dakı loqo — eyni şrift başqa başlıqlarda da var) */
[style*="padding:16px 32px;display:flex;align-items:center;gap:36px"]>[style*="font:800 24px Manrope"]{white-space:nowrap;flex:none}
@media (max-width:720px){
  [style*="padding:16px 32px;display:flex;align-items:center;gap:36px"]{gap:14px!important;padding:12px 16px!important}
  [style*="display:flex;gap:26px;font:500 14px Inter;margin-left:auto"]{gap:14px!important}
  [style*="display:flex;gap:26px;font:500 14px Inter;margin-left:auto"]>a:not([href="/bloq"]){display:none}
}
@media (max-width:420px){
  [style*="padding:16px 32px;display:flex;align-items:center;gap:36px"]>[style*="font:800 24px Manrope"]{font-size:21px!important}
  [style*="padding:16px 32px;display:flex;align-items:center;gap:36px"]>[style*="font:800 24px Manrope"] [style*="font:600 13px Inter"]{font-size:12px!important;margin-left:4px!important}
  [style*="padding:16px 32px;display:flex;align-items:center;gap:36px"]{gap:10px!important;padding:10px 14px!important}
  [style*="padding:16px 32px;display:flex;align-items:center;gap:36px"]>a[style*="padding:11px 22px"]{padding:9px 14px!important;font-size:13px!important;white-space:nowrap;flex:none}
  [style*="display:flex;gap:26px;font:500 14px Inter;margin-left:auto"]>a{white-space:nowrap}
}
/* bloq.html: dizaynın min-width blokları və siyahı sətirləri 360–390 px-də üfüqi
   sürüşmə yaradırdı (ölçüldü: scrollWidth 486 / innerWidth 360) — mətn kənardan kəsilirdi */
@media (max-width:600px){
  [style*="min-width:380px"],[style*="min-width:340px"],[style*="min-width:320px"],
  [style*="min-width:300px"]{min-width:0!important;flex-basis:100%!important;box-sizing:border-box}
  [style*="minmax(330px,1fr)"]{grid-template-columns:1fr!important}
  a[style*="display:flex;align-items:center;gap:18px;padding:18px 0"]{flex-wrap:wrap;gap:4px 12px!important}
  a[style*="display:flex;align-items:center;gap:18px;padding:18px 0"]>span[style*="width:118px"]{width:auto!important}
  a[style*="display:flex;align-items:center;gap:18px;padding:18px 0"]>span[style*="flex:1"]{flex:1 1 100%!important;order:2}
  a[style*="display:flex;align-items:center;gap:18px;padding:18px 0"]>span[style*="font:400 12px"]{order:3}
  a[style*="display:flex;align-items:center;gap:18px;padding:18px 0"]>span[style*="color:#16A34A;font:600 15px"]{display:none}
}
"""


AUDIT_TEXT_FIXES = {
    # 3.27 iki çarpaz xətt = dayanma (və durma) qadağandır; 3.28 tək çəp xətt = durma qadağandır
    "Bir çarpaz xətt dayanmağı, iki çarpaz xətt durmağı qadağan edir":
        "Bir çəp xətt (3.28) durmağı, iki çarpaz xətt (3.27) həm dayanmağı, həm durmağı qadağan edir",
    "bir çarpaz xətt dayanmanı, iki çarpaz xətt durmağı qadağan edir":
        "bir çəp xətt (3.28) durmağı, iki çarpaz xətt (3.27) həm dayanmağı, həm durmağı qadağan edir",
    "ƏN POPULYAR": "TÖVSİYƏ OLUNAN",
}


def fix_audit():
    """Audit 25.11.2026 düzəlişləri (idempotent, hər build-dən sonra işləyir).

    1) Ağ mətnli yaşıl düymələr: #16A34A üzərində ağ mətn 3.30:1 kontrast verir
       (WCAG AA 4.5:1 tələb edir) → #15803D (5.02:1). #16A34A brend rəngi kimi
       ikon, progress və ağ mətnsiz səthlərdə qalır.
    2) Dayanma/durma izahı və «ƏN POPULYAR» mətni.
    """
    n = 0
    style_re = re.compile(r'style="([^"]*)"')

    def _style(m):
        s = m.group(1)
        if "background:#16A34A" in s and re.search(r"color:\s*#(?:FFF|FFFFFF|fff|ffffff)\b", s):
            s = s.replace("background:#16A34A", "background:#15803D")
        return f'style="{s}"'

    for f in sorted(OUT.glob("*.html")):
        t = f.read_text(encoding="utf-8")
        out = style_re.sub(_style, t)
        for a, b in AUDIT_TEXT_FIXES.items():
            out = out.replace(a, b)
        if out != t:
            f.write_text(out, encoding="utf-8")
            n += 1
    return n


def inject_mobile_css():
    n = 0
    block = f'<style id="kd-mobile">{MOBILE_CSS}</style>'
    for f in sorted(OUT.glob("*.html")):
        t = f.read_text(encoding="utf-8")
        if "<!-- NAV" not in t:
            continue
        out = re.sub(r'<style id="kd-mobile">.*?</style>\n?', "", t, flags=re.S)
        out = out.replace("</head>", block + "\n</head>", 1)
        if out != t:
            f.write_text(out, encoding="utf-8")
            n += 1
    return n


# ── GA klik dinləyicisi bütün səhifələrdə yeni versiyaya ─────────────────────
def inject_click_tracking():
    n = 0
    for f in sorted(OUT.glob("*.html")):
        t = f.read_text(encoding="utf-8")
        out = re.sub(r'<script>document\.addEventListener\("click",function\(e\)\{var a=e\.target\.closest.*?</script>',
                     lambda m: CLICK_JS, t, flags=re.S)
        if out != t:
            f.write_text(out, encoding="utf-8")
            n += 1
    return n


# ── Bloq «Tətbiqi yüklə» → birbaşa mağaza (cihaza görə) ─────────────────────
# 🔴 03.11.2026: bloqdakı bütün «yüklə» düymələri `/#yukle`-yə (ana səhifə) gedirdi —
# telefonda oxucu əvvəl ana səhifəyə, sonra ikinci kliklə mağazaya çatırdı.
# İndi iPhone/iPad → App Store, Android → Google Play (UTM/ct ilə); masaüstündə
# link `/#yukle` qalır (orada hər iki mağaza nişanı var, QR yoxdur).
# `data-kd-store` = yerləşmə adı → Apple `ct`, Play `utm_campaign` (+ utm_content=slug).
BLOG_STORE_PLACEMENTS = [
    # (anchor-un hərfi başlanğıcı, placement)
    ('<a href="/#yukle" style="padding:11px 22px;', "blog_nav"),
    ('<a href="/#yukle" style="padding:13px 26px;', "blog_cta"),
    ('<a href="/#yukle">Keçdim-i yüklə</a>', "blog_related"),
    ('<a href="/#yukle" style="color:#22C55E">', "blog_footer"),
]


def _store_js() -> str:
    apple = APP_STORE + "?" + (f"pt={ASC_PROVIDER_TOKEN}&" if ASC_PROVIDER_TOKEN else "") + "ct="
    return (
        '<script id="kd-store">(function(){var u=navigator.userAgent||"",'
        'ios=/iPhone|iPad|iPod/.test(u)||(/Macintosh/.test(u)&&navigator.maxTouchPoints>1),and=/Android/i.test(u);'
        'if(!ios&&!and)return;var slug=location.pathname.replace(/^\\/|\\.html$/g,"")||"index";'
        'document.querySelectorAll("a[data-kd-store]").forEach(function(a){var c=a.getAttribute("data-kd-store");'
        f'a.href=ios?"{apple}"+c:"{PLAY_STORE}&referrer="+encodeURIComponent("utm_source={UTM_SOURCE}&utm_medium=blog&utm_campaign="+c+"&utm_content="+slug);'
        'a.removeAttribute("target");});})();</script>')


def inject_store_links():
    n = 0
    js = _store_js()
    files = sorted(OUT.glob("bloq-*.html")) + [OUT / "bloq.html"]
    for f in files:
        t = f.read_text(encoding="utf-8")
        out = t
        for start, place in BLOG_STORE_PLACEMENTS:
            tagged = start.replace('<a href="/#yukle"', f'<a href="/#yukle" data-kd-store="{place}"', 1)
            out = out.replace(start, tagged)
        out = re.sub(r'<script id="kd-store">.*?</script>\n?', "", out, flags=re.S)
        if "data-kd-store=" in out:
            out = out.replace("</body>", js + "\n</body>", 1)
        if out != t:
            f.write_text(out, encoding="utf-8")
            n += 1
    return n


# ── llms.txt — AI axtarış/cavab sistemləri üçün saytın qısa xəritəsi ──────────
LLMS_TXT = """# Keçdim

> Keçdim — Azərbaycanda imtahanlara hazırlıq tətbiqi (iOS və Android). Real formatda sınaq
> imtahanları, izahlı suallar, səhvlərin təkrarı və imtahan təqvimi. Azərbaycan dilində.
> Keçdim müstəqil hazırlıq tətbiqidir — DİM, DYP və dövlət qurumları ilə rəsmi əlaqəsi yoxdur.
> Məhsul sahibi: Protech (PROTECH SOLUTIONS GROUP, MMC), Bakı.

## İmtahanlar ({n} imtahan, tətbiqdəki sınaq formatı)

{exams}

Sual bazası: {questions} sual. Formatlar Keçdim-də modelləşdirilir; rəsmi qaydalar dəyişə bilər.

## Qiymət

- Pulsuz: tətbiq qeydiyyatsız işləyir, gündəlik pulsuz sual limiti, səhvlərin təkrarı həmişə pulsuz, offline həll.
- Keçdim+ (saytda bank kartı ilə, birdəfəlik, avtomatik yenilənmir): {plans}.
- Keçdim+ tətbiqdə: App Store / Google Play — avtomatik yenilənən abunə və ya imtahana qədər birdəfəlik paket (1 / 3 / 6 ay, sürücülük üçün ayrıca 30 gün; avtomatik yenilənmir); qiymət mağazada göstərilir.
- «Keçmədim»: real imtahandan keçmədiyini tətbiqdə qeyd edən, əvvəl ödəmiş istifadəçiyə 14 gün ərzində 1 ay yarı qiymətə (180 gündə bir dəfə).

## Əsas səhifələr

- [Ana səhifə]({site}/): imtahanlar, xüsusiyyətlər, qiymət
- [Abunə və ödəniş şərtləri]({site}/odenis)
- [İstifadə şərtləri]({site}/terms)
- [Məxfilik siyasəti]({site}/privacy)
- [Dəstək]({site}/support)
- [Bloq]({site}/bloq)

Keçdim+ saytda bank kartı ilə kecdim.az/plus ünvanında alınır (ödəniş səhifəsi, indekslənmir).

## Bilik bazası

- [Yol nişanları]({site}/yol-nisanlari): {signs} nişan, {groups} qrup, şəkillərlə
- [Nişan fərqləri]({site}/nisan-ferqleri): {pairs} qarışan nişan cütü və fərq izahı
- [İmtahan mövzuları]({site}/movzular): {topics} mövzu bələdçisi, izahlı nümunə suallar

## Tətbiq

- [App Store]({apple})
- [Google Play]({play})

## Bloq yazıları

{posts}

## Daha ətraflı

- [llms-full.txt]({site}/llms-full.txt): imtahan formatları, nişan kataloqu, fərqlər, mövzular və bloq yazılarının tam mətni
"""

# plus_plans cədvəlinin 03.11.2026 canlı dəyərləri (db: code, title, months, price_azn).
PLUS_PLANS_TEXT = "1 ay — 5,99 ₼ · 3 ay — 13,99 ₼ · 1 il — 33,99 ₼"


def write_llms_txt():
    posts = []
    for f in sorted(OUT.glob("bloq-*.html")):
        t = f.read_text(encoding="utf-8")
        m = re.search(r"<title>(.*?)(?:\s*\|\s*Keçdim)?</title>", t, re.S)
        title = html.unescape(m.group(1).strip()) if m else f.stem
        posts.append(f"- [{title}]({SITE}/{f.stem})")
    exams = "\n".join(f"- [{e['title']}]({SITE}/imtahanlar/{e['slug']}) — {e['rule']}" for e in EXAMS)
    import sys
    sys.path.insert(0, str(OUT / "tools"))
    import llms_full
    kb = llms_full.counts()
    body = LLMS_TXT.format(exams=exams, n=EXAM_N, questions=QUESTIONS_LABEL, plans=PLUS_PLANS_TEXT, site=SITE,
                           apple=APP_STORE, play=PLAY_STORE, posts="\n".join(posts), **kb)
    (OUT / "llms.txt").write_text(body, encoding="utf-8")
    llms_full.write(EXAMS, QUESTIONS_LABEL, PLUS_PLANS_TEXT, APP_STORE, PLAY_STORE)
    return len(posts)


def write_sitemap():
    """tools/seo.py: təmiz URL-lər, real lastmod (blog = məqalə tarixi, qalanı = əsl məzmun commit-i)."""
    import sys
    sys.path.insert(0, str(OUT / "tools"))
    import seo
    return seo.write_sitemap()


def inject_ga_static():
    """privacy/support/terms/confirmed əl ilə yazılmış statik fayllardır —
    onlar həm də ÇIXIŞ faylıdır, ona görə injektor iki tərəfli olmalıdır:
    GA_ID varsa köhnə bloku əvəzlə, boşdursa tamamilə SİL.
    (Əks halda GA_ID-ni boşaltmaq köhnə tagı fayllarda qoyub gedir.)"""
    tag = ""
    if GA_ID:
        tag = (f'<script async src="https://www.googletagmanager.com/gtag/js?id={GA_ID}"></script>\n'
               '<script>window.dataLayer=window.dataLayer||[];'
               'function gtag(){dataLayer.push(arguments)}gtag("js",new Date());'
               f'gtag("config","{GA_ID}",{{"anonymize_ip":true,"allow_google_signals":false}});</script>\n')
    n = 0
    for name in ("privacy.html", "support.html", "terms.html", "odenis.html", "odenis-netice.html", "plus.html", "confirmed.html"):
        f = OUT / name
        if not f.exists():
            continue
        t = f.read_text(encoding="utf-8")
        cleaned = re.sub(
            r'<script async src="https://www\.googletagmanager\.com/gtag/js\?id=[^"]*"></script>\n?'
            r'<script>window\.dataLayer.*?</script>\n?', "", t, flags=re.S)
        out = cleaned.replace("</head>", tag + "</head>", 1) if tag else cleaned
        if out != t:
            f.write_text(out, encoding="utf-8")
            n += 1
    return n


def _gverify() -> str:
    """GSC meta teqi — token yoxdursa boş sətir (heç nə əlavə olunmur)."""
    if not GOOGLE_VERIFY_META:
        return ""
    return f'<meta name="google-site-verification" content="{GOOGLE_VERIFY_META}">\n'



# ── v3 (02.12.2026): yeni enterprise landing + İmza check loqosu bütün səhifələrdə ─────────
# 🔴 Ana səhifə artıq dizayn ixracından DEYİL, `site-src/index.html`-dən gəlir (əl ilə yazılmış,
# 6 imtahan, 3D vizuallar, interaktiv sual nümunəsi, FAQ JSON-LD). Tam build `index.html`-i
# köhnə dizayndan yazsa belə, post() onu bu mənbə ilə ƏVƏZ EDİR — idempotentdir.
LANDING_SRC = OUT / "site-src" / "index.html"
LOGO_HTML = ('<span class="kd-logo" style="display:inline-flex;align-items:center;gap:.4em;vertical-align:middle">'
             '<img src="/img/app-icon.svg" alt="" width="30" height="30" style="width:1.3em;height:1.3em;border-radius:.3em;display:block">'
             'Keçdim</span>')
_OLD_LOGO_RE = re.compile(r'Ke<span style="position:relative;display:inline-block">c<svg[^>]*>\s*<path[^>]*></path>\s*</svg></span>dim')


def apply_landing() -> int:
    if not LANDING_SRC.exists():
        return 0
    t = LANDING_SRC.read_text(encoding="utf-8")
    t = re.sub(r"\{\{APPLE:([a-z_]+)\}\}", lambda m: html.escape(store_url("apple", m.group(1))), t)
    t = re.sub(r"\{\{PLAY:([a-z_]+)\}\}", lambda m: html.escape(store_url("play", m.group(1))), t)
    t = t.replace("{{EXAM_CARDS}}", exam_cards_html()).replace("{{EXAM_N}}", str(EXAM_N))
    if GA_ID and "googletagmanager" not in t:
        tag = (f'<script async src="https://www.googletagmanager.com/gtag/js?id={GA_ID}"></script>\n'
               '<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments)}gtag("js",new Date());'
               f'gtag("config","{GA_ID}",{{"anonymize_ip":true,"allow_google_signals":false}});'
               'document.addEventListener("click",function(e){var a=e.target.closest("a");if(!a)return;var h=a.href||"";'
               'if(/apps\\.apple\\.com|play\\.google\\.com/.test(h))gtag("event","app_click",{store:/apple/.test(h)?"apple":"play",placement:(h.match(/site_[a-z]+/)||[""])[0]});'
               'else if(a.getAttribute("href")==="#yukle")gtag("event","download_section_click");});</script>\n')
        t = t.replace("</head>", tag + "</head>", 1)
    f = OUT / "index.html"
    if not f.exists() or f.read_text(encoding="utf-8") != t:
        f.write_text(t, encoding="utf-8")
        return 1
    return 0


def inject_brand_logo() -> int:
    """Köhnə «Ke·c·dim» mətn-loqosunu və statik səhifələrdəki «K» qutusunu İmza check ikonu ilə əvəzlə."""
    n = 0
    for f in sorted(OUT.glob("*.html")):
        t = f.read_text(encoding="utf-8")
        o = _OLD_LOGO_RE.sub(LOGO_HTML, t)
        ICON = '<img src="/img/app-icon.svg" alt="" width="40" height="40" style="width:40px;height:40px;border-radius:10px;display:block">'
        o = re.sub(r'(<a href="/"[^>]*>)\s*<div class="logo">K</div>', lambda m: m.group(1) + ICON, o)
        o = re.sub(r'<div class="logo">K</div>\s*<strong>Keçdim</strong>',
                   '<a href="/" style="display:flex;align-items:center;gap:12px;color:inherit;text-decoration:none">' + ICON + '<strong>Keçdim</strong></a>', o)
        if o != t:
            f.write_text(o, encoding="utf-8")
            n += 1
    return n


# ── v3.2 (02.12.2026): 10 imtahan — canlı app + canlı DB ilə eyni siyahı, hər imtahana ayrıca səhifə ──────
# 🔴 HƏQİQƏT MƏNBƏYİ (02.12.2026 ölçüldü):
#   • app: kecdim-app release/1.1.18 `lib/features/exams/exam_option.dart` + `exams.meta` (ad, kod, alt mətn, rəng)
#   • DB (read-only): `exams` (is_active, sort_order), `exam_rules` (sual/müddət/keçid/bölmə),
#     `exam_variants` (aktiv qrup/ixtisas/dil), aktiv `questions` sayı (status='active', mövzu aktiv).
#   • TÖMER DB-də is_active=false → app-da görünmür → saytda da YOXDUR.
# Rəqəmlər dəyişəndə (yeni imtahan/qayda) bu cədvəli DB ilə yenidən tutuşdur; ətrafdakı kod dəyişmir.
# `bank` = aktiv sualın aşağı yuvarlaqlanmış sayı (10-a), `None` = imtahanın ÖZ bankı yoxdur (sertifikasiya MİQ bankını paylaşır).
EXAMS = [
    dict(slug="surucululuk-dyp", id="driving", title="Sürücülük · DYP", accent="#F5B800",
         img=("3d-car.webp", 480, 362, "3D oyuncaq maşın"), fmt=["10 sual", "15 dəqiqə", "ən çox 1 səhv"],
         desc="Yol nişanları, nişanlanma, üstünlük, dayanma və durma, ilk tibbi yardım — hər sualın qayda istinadı ilə izahı.",
         blog=("bloq-dyp-10-sehv", "DYP imtahanında ən çox səhv edilən 10 sual"),
         sections=[("Yol hərəkəti qaydaları", 10, None)], bank=960,
         rule="10 sual, 15 dəqiqə; ən çox 1 səhvə icazə var (keçmək üçün ən azı 9 düz cavab).",
         variants=None),
    dict(slug="dovlet-qulluqu", id="civil_service", title="Dövlət Qulluğu", accent="#0D9488",
         img=("3d-gov.webp", 453, 480, "3D dövlət binası"), fmt=["100 sual", "180 dəqiqə", "AB · AC · BA · BB"],
         desc="Qanunvericilik, məntiq, informatika və dil — alt-qrupuna uyğun sual bazası və fənlər üzrə hesabat.",
         blog=("bloq-dq-alt-qruplar", "Dövlət Qulluğu alt-qrupları arasında fərq"),
         sections=[("Qanunvericilik", 40, None), ("Məntiq", 30, None), ("İnformasiya texnologiyaları", 15, None), ("Azərbaycan dili", 15, None)],
         bank=1740, rule="100 sual, 180 dəqiqə. Sual bölgüsü bütün qruplarda eynidir.",
         variants=("Qrup", ["AB qrupu", "AC qrupu", "BA qrupu — rəhbər vəzifələr", "BB qrupu — icraçı vəzifələr"])),
    dict(slug="miq", id="miq", title="MİQ · Müəllim", accent="#4F46E5",
         img=("3d-easel.webp", 250, 480, "3D müəllim lövhəsi"), fmt=["60 sual", "150 dəqiqə", "keçid 40 bal"],
         desc="İxtisas və metodika blokları ayrıca — keçid üçün hər iki şərtə nə qədər yaxın olduğunu görürsən.",
         blog=("bloq-miq-kecid-bali", "MİQ-də keçid balı"),
         sections=[("İxtisas fənni", 40, "hər sual 2 bal, ən azı 34 bal"), ("Tədris metodikası və təlim strategiyaları", 20, "hər sual 1 bal, ən azı 6 bal")],
         bank=3190, rule="60 sual, 150 dəqiqə; maksimum 100 bal, keçid 40 bal (ixtisas bölməsində ≥34, metodikada ≥6).",
         variants=("İxtisas", ["Təsviri incəsənət", "Azərbaycan dili və ədəbiyyatı", "Biologiya", "Kimya", "İngilis dili", "Fransız dili",
                               "Coğrafiya", "Alman dili", "Tarix", "İnformatika", "Riyaziyyat", "Musiqi", "Fiziki tərbiyə", "Fizika",
                               "İbtidai sinif", "Rus dili (xarici dil)", "Rus dili və ədəbiyyatı", "Texnologiya"])),
    dict(slug="magistratura", id="masters", title="Magistratura", accent="#65A30D",
         img=("3d-cap.webp", 480, 253, "3D məzun papağı"), fmt=["95 sual", "210 dəqiqə"],
         desc="Məntiq, informatika və xarici dil — vaxtı bloklara bölməyi sınaqlarda məşq edirsən.",
         blog=("bloq-magistratura-95-sual-210-deqiqe", "95 sual üçün strategiya"),
         sections=[("Məntiq", 50, None), ("İnformatika", 25, None), ("Xarici dil", 20, None)], bank=240,
         bank_note="Xarici dil bankı. Məntiq və informatika Dövlət Qulluğu ilə paylaşılan bankdan gəlir.",
         rule="95 sual, 210 dəqiqə (3 saat 30 dəqiqə).", variants=("Dil", ["İngilis dili"])),
    dict(slug="sertifikasiya", id="sertifikasiya", title="Müəllim sertifikasiyası", accent="#0891B2",
         img=("3d-medal.webp", 251, 480, "3D medal"), fmt=["60 sual", "120 dəqiqə", "keçid 30 bal"],
         desc="Fənn bilikləri və metodika üzrə sınaqlar, zəif mövzular üzrə avtomatik məşq.",
         blog=("bloq-sertifikasiya-60-sual-120-deqiqe", "Sertifikasiya: plan və vaxt bölgüsü"),
         sections=[("İxtisas fənni", 50, None), ("Tədris metodikası və təlim strategiyaları", 10, None)], bank=None,
         bank_note="İxtisas və metodika sualları MİQ bankı ilə paylaşılır.",
         rule="60 sual, 120 dəqiqə; maksimum 60 bal, keçid 30 bal.",
         # 0120 (16.12.2026): 6 → 18 ixtisas; yeni 12-si MİQ ixtisas bankını paylaşır (exam_variants, canlı bazada 0120-dən SONRA)
         variants=("İxtisas", ["Təsviri incəsənət", "Azərbaycan dili və ədəbiyyatı", "Biologiya", "Kimya", "İngilis dili", "Fransız dili",
                               "Coğrafiya", "Alman dili", "Tarix", "İnformatika", "Riyaziyyat", "Musiqi", "Fiziki tərbiyə", "Fizika",
                               "İbtidai sinif", "Rus dili (xarici dil)", "Rus dili və ədəbiyyatı", "Texnologiya"])),
    dict(slug="buraxilis", id="buraxilis", title="Buraxılış — 11-ci sinif", accent="#DB2777",
         img=("3d-books.webp", 480, 374, "3D kitab yığını"), fmt=["56 sual", "180 dəqiqə", "3 fənn"],
         desc="Azərbaycan dili, riyaziyyat və xarici dil — DİM buraxılış formatında tam sınaqlar.",
         blog=("bloq-buraxilis-56-sual-180-deqiqe", "56 sual üzrə plan"),
         sections=[("Azərbaycan dili", 20, None), ("Xarici dil (ingilis)", 23, None), ("Riyaziyyat", 13, None)], bank=430,
         rule="56 sual, 180 dəqiqə (3 saat), 3 fənn.", variants=None),
    dict(slug="taksi", id="taxi", title="Taksi sürücüsü · DİM", accent="#CA8A04",
         img=("3d-car.webp", 480, 362, "3D oyuncaq maşın"), fmt=["20 sual", "60 dəqiqə", "keçid 10 bal"],
         desc="Sərnişin daşımalarını tənzimləyən aktlar və sürücünün etik davranışı üzrə sınaq.",
         blog=None,
         sections=[("Sərnişin daşımalarını tənzimləyən aktlar", 15, None), ("Sürücünün etik davranışı", 5, None)], bank=350,
         rule="20 sual, 60 dəqiqə; maksimum 20 bal, keçid 10 bal.", variants=None),
    dict(slug="ielts", id="ielts", title="IELTS hazırlığı", accent="#0EA5E9",
         img=("3d-books.webp", 480, 374, "3D kitab yığını"), fmt=["20 sual", "25 dəqiqə", "tətbiqdə sınaq formatı"],
         desc="Oxu və akademik lüğət məşqi: Academic Vocabulary & Grammar və Reading sualları.",
         blog=("bloq-ielts-nedir-format-ve-hazirliq", "IELTS Academic nədir: format, vaxt və hazırlıq planı"),
         sections=[("Academic Vocabulary & Grammar", 14, None), ("Reading", 6, None)], bank=230,
         rule="Tətbiqdəki məşq sınağı: 20 sual, 25 dəqiqə. Bu, rəsmi IELTS imtahanının formatı deyil.", variants=None),
    dict(slug="toefl", id="toefl", title="TOEFL hazırlığı", accent="#7C3AED",
         img=("3d-cap.webp", 480, 253, "3D məzun papağı"), fmt=["16 sual", "20 dəqiqə", "tətbiqdə sınaq formatı"],
         desc="2026 formatı: oxu və cümlə qurma. Vocabulary & Grammar, Reading, Writing & format bölmələri.",
         blog=("bloq-toefl-2026-yeni-format", "TOEFL iBT 2026: yenilənmiş format nə dəyişdi?"),
         sections=[("Vocabulary & Grammar", 8, None), ("Reading", 4, None), ("Writing & format", 4, None)], bank=350,
         rule="Tətbiqdəki məşq sınağı: 16 sual, 20 dəqiqə. Bu, rəsmi TOEFL imtahanının formatı deyil.", variants=None),
    dict(slug="tr-yos", id="yos", title="TR-YÖS hazırlığı", accent="#DC2626",
         img=("3d-easel.webp", 250, 480, "3D lövhə"), fmt=["24 sual", "30 dəqiqə", "tətbiqdə sınaq formatı"],
         desc="Sayısal Yetenek və Temel Matematik bölmələri üzrə sınaq.",
         blog=("bloq-tr-yos-azerbaycanli-telebe", "TR-YÖS: Azərbaycanlı tələbə üçün"),
         sections=[("Sayısal Yetenek", 12, None), ("Temel Matematik", 12, None)], bank=150,
         rule="Tətbiqdəki məşq sınağı: 24 sual, 30 dəqiqə. Bu, rəsmi YÖS imtahanının formatı deyil.", variants=None),
]
EXAM_N = len(EXAMS)


def _fmt_n(n: int) -> str:
    return f"{n:,}".replace(",", " ")


def _exam_bank(e) -> str:
    return f"{_fmt_n(e['bank'])}+ sual" if e.get("bank") else ""


def exam_cards_html() -> str:
    out = []
    for e in EXAMS:
        fn, w, h, alt = e["img"]
        chips = "".join(f"<span>{html.escape(c)}</span>" for c in e["fmt"])
        out.append(
            f'    <article class="exam"><div class="bar" style="background:{e["accent"]}"></div>'
            f'<div class="art"><img src="/img/{fn}" alt="{html.escape(alt)}" loading="lazy" width="{w}" height="{h}"></div>\n'
            f'      <h3>{html.escape(e["title"])}</h3><div class="fmt">{chips}</div>\n'
            f'      <p>{html.escape(e["desc"])}</p><a class="more" href="/imtahanlar/{e["slug"]}">Ətraflı →</a></article>')
    return "\n".join(out)


EXAM_PAGE_CSS = """
.ex-hero{padding:56px 0 30px}.ex-hero h1{font-size:clamp(30px,4vw,46px);line-height:1.1;margin:10px 0 14px}
.ex-hero .fmt{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0 18px}.ex-hero .fmt span{font:600 14px Inter;padding:6px 12px;border-radius:999px;background:var(--tint);color:var(--deep)}
.ex-crumb{font:500 14px Inter;color:var(--mut)}.ex-crumb a{color:var(--cta)}
.ex-grid{display:grid;grid-template-columns:1.4fr 1fr;gap:34px;align-items:start}.ex-art img{max-height:240px;width:auto;max-width:100%}
.ex-sec{padding:26px 0}.ex-sec h2{font-size:26px;margin-bottom:14px}
.ex-tbl{width:100%;border-collapse:collapse;background:#fff;border:1px solid var(--line);border-radius:14px;overflow:hidden}
.ex-tbl th,.ex-tbl td{padding:12px 16px;text-align:left;border-bottom:1px solid var(--line);font:500 15.5px Inter}.ex-tbl th{background:#F1F3EF;font-weight:700}.ex-tbl td:nth-child(2){white-space:nowrap}
.ex-vars{display:flex;flex-wrap:wrap;gap:8px}.ex-vars span{font:600 14px Inter;padding:7px 12px;border-radius:999px;background:#F1F3EF}
.ex-note{color:var(--mut);font-size:15px;margin-top:12px}.ex-others{display:flex;flex-wrap:wrap;gap:8px}.ex-others a{font:600 14px Inter;padding:8px 14px;border-radius:999px;background:#fff;border:1px solid var(--line)}
@media(max-width:860px){.ex-grid{grid-template-columns:1fr}.ex-art{order:-1}.ex-tbl th,.ex-tbl td{padding:10px 12px;font-size:14.5px}}
"""


def _resolve_store(t: str) -> str:
    t = re.sub(r"\{\{APPLE:([a-z_0-9]+)\}\}", lambda m: html.escape(store_url("apple", m.group(1))), t)
    return re.sub(r"\{\{PLAY:([a-z_0-9]+)\}\}", lambda m: html.escape(store_url("play", m.group(1))), t)


def landing_shell() -> dict:
    """Landing-in CSS/menyu/altlıq/CTA-sı — bilik bazası səhifələri (tools/kb_pages.py) eyni dizaynı işlədir."""
    src = LANDING_SRC.read_text(encoding="utf-8")
    fix = lambda s: re.sub(r'href="#([a-z]+)"', r'href="/#\1"', s)
    ga = ""
    if GA_ID:
        ga = (f'<script async src="https://www.googletagmanager.com/gtag/js?id={GA_ID}"></script>\n'
              '<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments)}gtag("js",new Date());'
              f'gtag("config","{GA_ID}",{{"anonymize_ip":true,"allow_google_signals":false}});'
              'document.addEventListener("click",function(e){var a=e.target.closest("a");if(!a)return;var h=a.href||"";'
              'if(/apps\\.apple\\.com|play\\.google\\.com/.test(h))gtag("event","app_click",{store:/apple/.test(h)?"apple":"play",placement:(h.match(/site_[a-z_]+/)||[""])[0]});});</script>\n')
    stores = "".join(m.group(0) for m in re.finditer(r'<a class="store" href="\{\{(?:APPLE|PLAY):site_hero\}\}".*?</a>', src, re.S))
    return {"css": re.search(r"<style>(.*?)</style>", src, re.S).group(1), "exam_css": EXAM_PAGE_CSS,
            "nav": fix(re.search(r'<header class="nav".*?</header>', src, re.S).group(0)),
            "foot": fix(re.search(r"<footer>.*?</footer>", src, re.S).group(0)),
            "cta": re.search(r"<!-- CTA -->(.*?)<!-- FOOTER -->", src, re.S).group(1),
            "stores": stores, "ga": ga, "resolve": _resolve_store}


def _az_lower(t: str) -> str:
    """Azərbaycan kiçik hərfi: Python .lower() «İ»-ni «i̇» (i + birləşən nöqtə) edir → «i̇xtisas» görünürdü."""
    return t.replace("İ", "i").replace("I", "ı").lower()


def build_exam_pages() -> int:
    """`imtahanlar/<slug>.html` — hər imtahana ayrıca səhifə (cleanUrls → /imtahanlar/<slug>).
    Dizayn (CSS, menyu, altlıq) `site-src/index.html`-dən götürülür, rəqəmlər EXAMS cədvəlindən."""
    if not LANDING_SRC.exists():
        return 0
    src = LANDING_SRC.read_text(encoding="utf-8")
    css = re.search(r"<style>(.*?)</style>", src, re.S).group(1)
    nav = re.search(r'<header class="nav".*?</header>', src, re.S).group(0)
    foot = re.search(r"<footer>.*?</footer>", src, re.S).group(0)
    cta = re.search(r"<!-- CTA -->(.*?)<!-- FOOTER -->", src, re.S).group(1)
    fix = lambda s: re.sub(r'href="#([a-z]+)"', r'href="/#\1"', s)
    nav, foot = fix(nav), fix(foot)
    outdir = OUT / "imtahanlar"
    outdir.mkdir(exist_ok=True)
    n = 0
    for e in EXAMS:
        url = f"{SITE}/imtahanlar/{e['slug']}"
        fn, w, h, alt = e["img"]
        total = sum(c for _, c, _ in e["sections"])
        title = f"{e['title']} — format, sual sayı və hazırlıq | Keçdim"
        descr = (f"{e['title']}: {', '.join(e['fmt'])}. {e['desc']} Keçdim tətbiqində sınaq imtahanı və ağıllı təkrar.")
        def _row(nm, c, x):
            extra = ' <small style="color:var(--mut)">(' + html.escape(x) + ')</small>' if x else ""
            return f"<tr><td>{html.escape(nm)}{extra}</td><td>{c} sual</td></tr>"
        rows = "".join(_row(nm, c, x) for nm, c, x in e["sections"])
        rows += f"<tr><th>Cəmi</th><th>{total} sual</th></tr>"
        bank = ""
        if e.get("bank"):
            bank = f"<p class=\"ex-note\">Sual bankı: <b>{_exam_bank(e)}</b>" + (f" — {html.escape(e['bank_note'])}" if e.get("bank_note") else "") + "</p>"
        elif e.get("bank_note"):
            bank = f"<p class=\"ex-note\">{html.escape(e['bank_note'])}</p>"
        var = ""
        if e.get("variants"):
            lab, items = e["variants"]
            var = (f'<div class="ex-sec"><h2>Tətbiqdə seçilən {_az_lower(lab)}</h2><div class="ex-vars">'
                   + "".join(f"<span>{html.escape(i)}</span>" for i in items) + "</div></div>")
        blog = ""
        if e.get("blog"):
            blog = f'<p class="ex-note">Əlaqəli yazı: <a href="/{e["blog"][0]}" style="color:var(--cta);font-weight:600">{html.escape(e["blog"][1])} →</a></p>'
        import sys as _sys
        _sys.path.insert(0, str(OUT / "tools"))
        import kb_pages as _kb
        import seo as _seo
        kb_links = _kb.exam_links_html(e["slug"])
        others = "".join(f'<a href="/imtahanlar/{o["slug"]}">{html.escape(o["title"])}</a>' for o in EXAMS if o is not e)
        ld = json.dumps({"@context": "https://schema.org", "@graph": [
            {"@type": "WebPage", "@id": url, "url": url, "name": title, "inLanguage": "az", "description": descr,
             "isPartOf": {"@id": SITE + "/#website"}, "publisher": {"@id": SITE + "/#org"}},
            {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Keçdim", "item": SITE + "/"},
                {"@type": "ListItem", "position": 2, "name": "İmtahanlar", "item": SITE + "/#imtahanlar"},
                {"@type": "ListItem", "position": 3, "name": e["title"], "item": url}]},
            _seo.org_node(), _seo.website_node()]}, ensure_ascii=False)
        ga = ""
        if GA_ID:
            ga = (f'<script async src="https://www.googletagmanager.com/gtag/js?id={GA_ID}"></script>\n'
                  '<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments)}gtag("js",new Date());'
                  f'gtag("config","{GA_ID}",{{"anonymize_ip":true,"allow_google_signals":false}});'
                  'document.addEventListener("click",function(e){var a=e.target.closest("a");if(!a)return;var h=a.href||"";'
                  'if(/apps\\.apple\\.com|play\\.google\\.com/.test(h))gtag("event","app_click",{store:/apple/.test(h)?"apple":"play",placement:(h.match(/site_[a-z_]+/)||[""])[0]});});</script>\n')
        stores = "".join(m.group(0) for m in re.finditer(r'<a class="store" href="\{\{(?:APPLE|PLAY):site_hero\}\}".*?</a>', src, re.S)).replace(
            "site_hero", "site_exam_" + e["slug"].replace("-", "_"))
        page = f"""<!DOCTYPE html>
<html lang="az">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(descr)}">
<link rel="canonical" href="{url}">
<meta name="theme-color" content="#15803D">
<link rel="icon" href="/favicon.svg" type="image/svg+xml"><link rel="icon" href="/favicon-32.png" sizes="32x32" type="image/png"><link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta property="og:type" content="website"><meta property="og:site_name" content="Keçdim"><meta property="og:locale" content="az_AZ">
<meta property="og:title" content="{html.escape(title)}"><meta property="og:description" content="{html.escape(descr)}">
<meta property="og:url" content="{url}"><meta property="og:image" content="{SITE}/og-image.png">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{SITE}/og-image.png">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@700;800&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
<script type="application/ld+json">{ld}</script>
<style>{css}{EXAM_PAGE_CSS}</style>
{ga}</head>
<body>
{nav}
<main><section class="ex-hero" style="padding-bottom:10px"><div class="wrap ex-grid">
  <div>
    <div class="ex-crumb"><a href="/">Keçdim</a> › <a href="/#imtahanlar">İmtahanlar</a> › {html.escape(e['title'])}</div>
    <h1>{html.escape(e['title'])}: format və hazırlıq</h1>
    <div class="fmt">{"".join(f"<span>{html.escape(c)}</span>" for c in e["fmt"])}</div>
    <p class="lead" style="color:var(--mut);font-size:18px">{html.escape(e['desc'])}</p>
    <p class="ex-note">{html.escape(e['rule'])}</p>
    <div class="stores" style="display:flex;flex-wrap:wrap;gap:12px;margin-top:18px">
      {stores}
    </div>
  </div>
  <div class="ex-art"><img src="/img/{fn}" alt="{html.escape(alt)}" width="{w}" height="{h}"></div>
</div></section>
<section class="ex-sec"><div class="wrap">
  <h2>Tətbiqdə imtahanın quruluşu</h2>
  <table class="ex-tbl"><tr><th>Bölmə</th><th>Sual sayı</th></tr>{rows}</table>
  {bank}
</div></section>
{('<section class="ex-sec"><div class="wrap">' + var + '</div></section>') if var else ''}
{kb_links}
<section class="ex-sec"><div class="wrap">{blog}
  <p class="ex-note">Keçdim müstəqil hazırlıq tətbiqidir — DİM, DYP və dövlət qurumları ilə rəsmi əlaqəsi yoxdur. Rəsmi qaydalar dəyişə bilər; yekun mənbə həmişə müvafiq qurumun sənədidir.</p>
  <h2 style="margin-top:28px">Digər imtahanlar</h2><div class="ex-others">{others}</div>
</div></section></main>
<!-- CTA -->{cta}<!-- FOOTER -->
{foot}
</body>
</html>
"""
        page = _resolve_store(page)
        # imtahan səhifəsində "sual nümunəsi"/qiymət bölməsi yoxdur: CTA blokundakı #yukle linki ana səhifəyə getməlidir
        (outdir / f"{e['slug']}.html").write_text(page, encoding="utf-8")
        n += 1
    return n



def post() -> None:
    """Çıxış fayllarına post-proses qaydaları — dizayn mənbəyi lazım DEYİL.

    Tam qurmadan sonra `main()` bunu çağırır; mənbə əlçatmaz olanda (bax SRC
    qeydi) və ya `tools/gen_posts.py`-dan sonra `python3 build.py --post` ilə
    tək işlədilir. Hər addım idempotentdir.
    """
    inject_ga_static()
    lp = apply_landing()      # v3: yeni enterprise ana səhifə (site-src/index.html)
    ne = build_exam_pages()   # v3.2: imtahanlar/<slug>.html (10 imtahan)
    bl = inject_brand_logo()  # v3: İmza check loqosu bütün səhifələrdə
    print(f"   + landing: {lp} · imtahan səhifəsi: {ne} · yeni loqo: {bl} səhifə")
    fx = fix_facts()        # əvvəl: köhnə çıxış mətnlərini yeni dəyərlərə köçürür
    px = fix_pricing()
    ck = inject_click_tracking()
    st = inject_store_links()
    fa = fix_audit()      # audit: kontrast + dayanma/durma + ƏN POPULYAR
    mb = inject_mobile_css()
    # 🔴 02.12.2026 (SEO Faza 1+2): bilik bazası səhifələri → texniki SEO keçidi → sitemap/llms (bu SIRA ilə)
    import sys
    sys.path.insert(0, str(OUT / "tools"))
    import kb_pages, seo
    kbr = kb_pages.build_all(landing_shell(), EXAMS)
    sr = seo.run_all()
    seo.write_robots()
    nurl = write_sitemap()
    nl = write_llms_txt()
    print(f"   + bilik bazası: {kbr['files']} fayl · SEO keçidi: {sr['changed']}/{sr['pages']} səhifə dəyişdi")
    # IndexNow açarı — Bing/Yandex-ə yeni URL-ləri dərhal bildirmək üçün.
    # 🔴 Google IndexNow-u DƏSTƏKLƏMİR (onun sitemap ping-i də 2023-də ləğv olundu),
    # ona görə Google tərəfi Search Console ilə gedir.
    INDEXNOW_KEY = "b94b7b1f07f2d56218179b68ae0496ad"
    (OUT / f"{INDEXNOW_KEY}.txt").write_text(INDEXNOW_KEY, encoding="utf-8")

    # Google «HTML faylı» üsulu — məzmun faylın öz adından ibarətdir.
    if GOOGLE_VERIFY_FILE:
        (OUT / GOOGLE_VERIFY_FILE).write_text(
            f"google-site-verification: {GOOGLE_VERIFY_FILE}\n", encoding="utf-8")
        print(f"   + GSC doğrulama faylı: {GOOGLE_VERIFY_FILE}")

    print(f"   + qiymət bloku: {px} əvəzləmə · fakt düzəlişi: {fx} əvəzləmə")
    print(f"   + klik ölçməsi yeniləndi: {ck} səhifə · bloq mağaza linkləri: {st} səhifə")
    print(f"   + mobil başlıq CSS: {mb} səhifə")
    print(f"   + sitemap.xml ({nurl} URL) + robots.txt + llms.txt ({nl} yazı)")


def main() -> None:
    written = []
    for src in PAGES:
        if not (SRC / src).exists():
            raise SystemExit(f"🔴 mənbə yoxdur: {src}")
        out = PAGES[src][0]
        (OUT / out).write_text(convert(src), encoding="utf-8")
        written.append(out)

    written += build_new_posts()
    n = inject_index_cards()
    rel = inject_related()
    print(f"   ↳ {n} yeni yazı bloq siyahısına əlavə edildi")
    print(f"✅ {len(written)} səhifə quruldu: {', '.join(written)}")
    print(f"   + «Oxşar yazılar» bloku: {rel} səhifə")
    print("   🔴 tools/gen_posts.py yazıları üçün: python3 tools/gen_posts.py && python3 build.py --post")
    post()


if __name__ == "__main__":
    import sys
    if "--post" in sys.argv:
        post()
    else:
        main()
