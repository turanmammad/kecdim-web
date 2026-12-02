# Keçdim: `kecdim.pro-tech.az` → `kecdim.az` — köçürmə planı

Tarix: 2026-12-02 · Hazırladı: Berners (Veb) · Status: **YALNIZ PLAN + hazır kod (branch `feat/kecdim-az`, deploy edilməyib)**.
DNS tərəfi (zona, qeydlər, e-poçt DNS-i): `DOMAIN_MIGRATION_DNS.md` (Prometey). Bu sənəd onu tamamlayır: inventar, hosting, sıra, risklər, rollback.

Əsas qayda: köhnə domen QIRILMIR. `kecdim.pro-tech.az/*` → `https://kecdim.az/*` **301**, path + query (`?ref=KOD`) saxlanır, ən azı 12 ay.

---

## 0. Canlı ölçülmüş vəziyyət (02.12.2026)

| Sual | Cavab | Mənbə |
|---|---|---|
| Sayt harada | **GitHub Pages**, repo `turanmammad/kecdim-web`, `CNAME` = `kecdim.pro-tech.az`, DNS-only (`turanmammad.github.io`) | `curl -I` → `server: GitHub.com`; `dig` |
| `kecdim.az` | NS = Cloudflare (`eric/nina`), **A/CNAME yoxdur** → açılmır | `dig` |
| `pro-tech.az` DNS | Cloudflare (eyni NS cütü) → redirect qaydası CF-də qurula bilər | `dig NS` |
| Admin | `admin.kecdim.pro-tech.az` → Vercel (`kecdim-admin`) | `dig`, `vercel.json` |
| Supabase Auth `site_url` | `https://kecdim.pro-tech.az/confirmed.html` | Management API (oxu) |
| Supabase Auth `uri_allow_list` | `https://kecdim.pro-tech.az/**, https://turanmammad.github.io/kecdim-web/**, az.kecdim://**` | eyni |
| Supabase Auth SMTP sender | `noreply@kecdim.pro-tech.az` (Resend) | eyni |
| Auth mail şablonları | `pro-tech` istinadı **yoxdur** (OTP kodlu, link yox) | eyni |
| Edge secret-lər (yalnız adlar) | `KECDIM_SITE_URL`, `GSC_SITE`, `KAPITAL_*` mövcuddur; dəyərləri oxunmayıb | Management API `/secrets` |
| App Store privacy URL | `https://kecdim.pro-tech.az/privacy.html` (appInfo, en-US + en-GB, həm canlı, həm gözləyən) | `asc.py get` |
| App Store support / marketing | `…/support.html` · `…/` (1.1.16 canlı, 1.1.17 WAITING_FOR_REVIEW) | `asc.py get` |
| Play `contactWebsite` | `https://kecdim.pro-tech.az` (edit açılıb və SİLİNİB, dəyişiklik yazılmayıb) | Play API `edits.details` |
| iOS Associated Domains / Android App Links | **YOXDUR** (`Runner.entitlements`-də `associated-domains` 0; manifest-də yalnız `az.kecdim` sxemi) → universal link domenə bağlı deyil | grep |
| Kapital terminal | `E1180210`, qeydiyyatdakı sayt adı **«WWW.KECDIM.PRO-TECH.AZ»** (MCC 8244) | `kecdim-supabase/docs/kapital-bank.md:4` |

---

## 1. Tam inventar (`fayl:sətir`)

### 1.1 Sayt — `~/projects/kecdim-web` (45 fayl, 302 sətir; hamısı branch-də düzəldilib)
- `CNAME:1` — `kecdim.pro-tech.az` (**branch-də DƏYİŞMƏYİB**, bax §2/§3 addım 7).
- `index.html:8,16,17,22` canonical, og:url, og:image, twitter:image; `index.html:56` JSON-LD (MobileApplication `url`/`downloadUrl`); `index.html:287` əlaqə bloku `🌐 kecdim.pro-tech.az`.
- `plus.html:8,16,17,22`; `odenis.html:8,16,17,22,72,135,235`; `odenis-netice.html:9`; `terms.html:8,115`; `privacy.html:88`; `bloq.html:8,16,17,22,372`.
- 31 bloq yazısı (`bloq-*.html`): hər birində canonical, og:url, og:image, twitter:image, JSON-LD `mainEntityOfPage`, footer linki (9-10 sətir).
- `sitemap.xml` (38 `<loc>`), `robots.txt:3` (`Sitemap:`), `llms.txt` (38 link).
- Generator mənbələri (rebuild köhnə domeni geri qaytarmasın): `build.py:6,39` (`SITE`), `build.py:74,179,180,208-211` (şərh + `LINKS`), `build.py:338,343,570,575`; `tools/gen_posts.py:10,51`; `ga-qos.sh:36`.
- `hreflang` yoxdur. `get.html`, `confirmed.html`, `support.html` mütləq domen saxlamır.
- **Dəyişməyənlər (qəsdən):** `info@pro-tech.az` (e-poçt qutusu: `kecdim.az` üçün MX yoxdur), `https://pro-tech.az` (ana şirkət, Protech linki), `Protech LLC` mətnləri.
- Əl ilə baxılmalı: `get-qr.svg` (QR, daxilində `kecdim.pro-tech.az/get?src=…` kodlanıb; köhnə QR 301 ilə işləyəcək, amma yenisi üçün `qrcode`/`segno` modulu bu maşında YOXDUR); IG bio linki; `b94b7b1f….txt` (IndexNow açarı, yeni hostda avtomatik eyni fayldır).
- `plus.html:120-125` Supabase JS sessiyası `localStorage` (`storageKey: kecdim-web`) **origin-ə bağlıdır** → köçdən sonra saytda girişli istifadəçilər bir dəfə yenidən daxil olacaq (təhlükəli deyil, xəbərdarlıq).

### 1.2 Tətbiq — `~/projects/kecdim-app-1115` (branch `release/1.1.18`) və `kecdim-app` (eyni sətirlər)
| Sabit | Yer | Dəyər |
|---|---|---|
| `kPrivacyUrl` | `lib/features/settings/settings_screen.dart:15` | `…/privacy.html` |
| `kSupportUrl` | `settings_screen.dart:16` | `…/support.html` |
| bloq linki | `lib/features/blog/blog_screen.dart:68` + mətn `:79` | `…/bloq.html`, «kecdim.pro-tech.az — imtahan qaydaları…» |
| `kSiteUrl` | `lib/features/profile/referral_share.dart:10`, şərh `:12` | `https://kecdim.pro-tech.az/` (referal linki `?ref=KOD` və paylaşma mətni buradan) |
| `kTermsUrl` | `lib/features/plus/plus_screen.dart:24` | `…/terms.html` |
| dəstək e-poçtu | `plus_screen.dart:33` | `mailto:info@pro-tech.az` (dəyişmir) |
| testlər | `test/signup_growth_test.dart:45-46`, `test/features_1118_widget_test.dart:78,106`, `test/plus_cancel_note_test.dart:13,16` | referal URL gözləntiləri |
| Play data safety | `store/play/data-safety.csv:11,15` | `…/privacy.html#hesab-silme` (hesab silmə URL-i) |
| doc | `scripts/play_traffic.py:7` | şərh |
- Deep link: `Info.plist` yalnız `az.kecdim` sxemi + Google `REVERSED_CLIENT_ID`; `AndroidManifest.xml:32-37` yalnız `az.kecdim` sxemi. **https domen əsaslı link YOXDUR** → domen dəyişikliyi deep link-ə toxunmur.
- `kecdim.firebasestorage.app` Firebase adıdır, domenlə əlaqəsi yoxdur.

### 1.3 Supabase — `~/projects/kecdim-supabase` (layihə `upamgtjretcubklievpe`)
- `functions/kapital-pay/index.ts:37` — `SITE = KECDIM_SITE_URL ?? "https://kecdim.pro-tech.az"`; `:350` banka qayıdış `…/odenis-netice.html?o=…&s=…`. **Secret `KECDIM_SITE_URL` mövcuddur** (dəyəri oxunmayıb) → dəyişən env + default.
- `functions/blog-stats/index.ts:98-101` — `GSC_SITE` secret-i (şərhdə `sc-domain:pro-tech.az`). Yeni domendəki səhifələr bu property-də olmayacaq → GSC rəqəmləri boş qalar (bax §4 R6).
- `report-reply-push`, `_shared`, `delete-account`, `iap-*`: domen istinadı **yoxdur** (grep).
- Auth: §0 cədvəli. Dəyişdiriləcək: `site_url`, `uri_allow_list` (ƏLAVƏ), `smtp_admin_email` (Variant 1-də dəyişmir).
- Miqrasiya mətnləri (yalnız mətn/şərh, davranışa təsir etmir): `0042_push_and_integrations.sql:73,75` (admin «İnteqrasiyalar» səhifəsində göstərilən etiketlər: `noreply@kecdim.pro-tech.az`, GA4 `kecdim.pro-tech.az`) → köhnə miqrasiyanı redaktə ETMƏ, yeni miqrasiya ilə `integrations` cədvəlini yenilə; `0038:1`, `0055:19` (`kapital-test@pro-tech.az`, test hesabı), `0057:28,42` (`@pro-tech.az` filtri: test/daxili hesabı ayırır, dəyişmir); `docs/kapital-bank.md:4,117`.
- **Kapital Bank:** terminal `E1180210` «WWW.KECDIM.PRO-TECH.AZ» adı ilə qeydiyyatdadır (`docs/kapital-bank.md:4`). Bankın callback-i bizim Supabase URL-nə gedir (`/kapital-pay/return/<uuid>`), yəni callback domenə bağlı DEYİL; amma bank merchant-in sayt adını və qaytarma ünvanını yoxlaya bilər — bankdan yazılı təsdiq lazımdır (bax §4 R2).

### 1.4 Admin — `~/projects/kecdim-admin`
- `vercel.json` CSP `connect-src` yalnız Supabase hostudur → **domenə bağlı deyil, dəyişməyə ehtiyac yoxdur**. Auth `redirectTo`/OAuth istifadəsi yoxdur (`grep`).
- Yalnız mətn: `README.md:3`, `src/lib/mock.ts` (test e-poçtları), `scripts/shots095.mjs:41`. Admin hostunu `admin.kecdim.az`-a keçirmək **ixtiyaridir** (Prometey addım 5).

### 1.5 Mağazalar
- **App Store** (app `6793411739`): Privacy Policy URL (appInfo: `e9283a00-…` gözləyən və `efec2a7b-…` canlı, en-US + en-GB), Support URL + Marketing URL (appStoreVersion lokalizasiyası, en-US + en-GB; 1.1.16 canlı, 1.1.17 WAITING_FOR_REVIEW). Canlı versiyada support/marketing dəyişməz, **1.1.18 versiyasında** təyin olunur; privacy URL appInfo-dur (redaktə olunan appInfo-da dəyişir).
- **Play:** `contactWebsite` (`edits.details.patch`, API ilə dəyişir); **Privacy Policy URL və Data Safety «hesab silmə URL-i»** Play Console formasındadır (API ilə OXUNMADI, əl ilə baxmaq lazımdır); listing mətnləri (`kecdim-app/store/play`).
- Listing mətnlərində «Məxfilik siyasəti: kecdim.pro-tech.az/privacy · İstifadə şərtləri: …/terms» sətri: `store/v3-2026-12-02/az-fixed/{listing/play-az-AZ.md,listing/appstore-en-GB.md,scripts/listing.py,scripts/listing_az.py}` və `v3b-2026-12-02`, `Kecdim-v3-iPad-Store/*` (cəmi **26 fayl**, `grep -rIl kecdim.pro-tech.az store`); `store/**/src/tpl.py:16` `SITE = "kecdim.pro-tech.az"` (banner/skrinşot generatoru: yenidən render lazımdır, çünki domen şəkillərin içinə yazılır).

### 1.6 Digər
- `kecdim-app/brand/KECDIM_BRIEF.md:29` (`⛔ kecdim.az açılmır` — köhnəlir), `:442,:444` (bio mətni, `…/get?src=ig`), `:585` (`destek@kecdim.az` köhnə brend faylı qeydi).
- Google Analytics: ölçmə ID `G-FXBNW1V7D0` **dəyişmir**; data stream URL-i yenilənir. Search Console: yeni property.

---

## 2. Hosting

**Fakt:** sayt GitHub Pages-dədir. GitHub Pages-də **bir repo = bir custom domen**. Yəni «sayt iki domendə eyni anda açılır» (tapşırığın 2-ci addımı) tək repo ilə **mümkün deyil**; `CNAME` faylını `kecdim.az`-a dəyişən an köhnə domen 404 verir, yeni domenin HTTPS sertifikatı isə (Let's Encrypt, GitHub verir) 15 dəqiqədən bir neçə saata qədər gecikə bilər → boşluq.

Seçimlər:
- **A (tövsiyə): ikinci Pages repo.** `turanmammad/kecdim-web-az` (eyni məzmun, branch `feat/kecdim-az` içindəki fayllar, `CNAME` = `kecdim.az`). Köhnə repo toxunulmaz qalır və `kecdim.pro-tech.az`-ı verməyə davam edir. Yeni domen sertifikatını əvvəlcədən alır və test olunur. Kəsim günü köhnə hostda yalnız Cloudflare 301 qaydası aktiv olur (köhnə host CF proxy arxasına keçir, origin artıq vacib deyil). Yeni repo yaratmaq = Turanın «hə»si. Kəsimdən sonra mənbə repo qərarı: `kecdim-web-az`-ı əsas et, köhnəni 12 aydan sonra arxivlə.
- **B: Vercel statik layihə** (build yox, kök qovluq). İki domen eyni layihəyə qoşulur, redirect `vercel.json`-dadır, DNS Vercel dəyərləri ilə. Üstünlük: dual-serve + ani rollback. Mənfi: yeni deploy boru xətti, `/privacy`-tipli uzantısız URL-lər üçün rewrite lazımdır (GitHub Pages `/privacy` → `privacy.html` verir; mağaza listinqləri bu formanı işlədir), yoxlanmayıb.
- **C: tək repo, `CNAME` dəyişir** (Prometey sənədinin 3-cü addımı). Ən sadə, amma yuxarıdakı boşluq riski var. Yalnız qısa gecə pəncərəsində və əvvəlcədən `curl --resolve` testi ilə.

**301 necə qurulur (köhnə layihəni dəyişmədən):** `pro-tech.az` zonasında (Cloudflare) `kecdim` qeydi **proxied** olur + Single Redirect:
- Şərt: `(http.host eq "kecdim.pro-tech.az")`
- Hədəf (dinamik): `concat("https://kecdim.az", http.request.uri.path)`, «Preserve query string» = açıq, status **301**.
- Admin üçün ayrı qayda yalnız admin köçürülürsə.
`vercel.json` ilə redirect yalnız B variantında: `{"redirects":[{"source":"/:path*","has":[{"type":"host","value":"kecdim.pro-tech.az"}],"destination":"https://kecdim.az/:path*","permanent":true}]}`. Query Vercel-də avtomatik saxlanır.

---

## 3. İcra sırası (hər addımın yoxlaması və rollback-i)

Turan tərəfindən əvvəlcədən: `kecdim.az` sahiblik + bitmə tarixi (Prometey §2), Kapital Bank təsdiqi (R2), hosting seçimi (A/B/C).

| # | Addım | Yoxlama (real) | Rollback |
|---|---|---|---|
| 0 | Backup: DNS ixracı iki zonadan (`~/backups/dns-kecdim-20261202/`), `kecdim-web` git tag `pre-domain-migration-20261202`, Auth konfiqinin JSON nüsxəsi (`config/auth` çıxışı, sirrsiz) | fayllar yerindədir | — |
| 1 | `kecdim.az` DNS + SSL (Prometey §3.1; A varianti: ikinci Pages repo + `CNAME kecdim.az`, HTTPS enforce) | `curl -I https://kecdim.az/` → 200, sertifikat `kecdim.az`; `/privacy`, `/terms`, `/plus.html`, `/sitemap.xml` 200 | zonadakı yeni qeydləri sil |
| 2 | Sayt iki domendə açıqdır (A/B variantlarında): köhnədə köhnə məzmun, yenidə `feat/kecdim-az` məzmunu | hər iki hostda canonical öz hostunu göstərir (`curl -s … \| grep canonical`) | yeni repo/qeydi sil |
| 3 | Supabase Auth: `uri_allow_list`-ə `https://kecdim.az/**` **ƏLAVƏ** (köhnələr qalır); sonra `site_url` → `https://kecdim.az/confirmed.html`. Real signup ilə yoxla (gmail, `example.com` DEYİL) | təsdiq məktubu → `confirmed.html` kecdim.az-da açılır | `config/auth` nüsxəsi ilə PATCH geri |
| 4 | Kapital: bank təsdiqi ALINANDAN SONRA `KECDIM_SITE_URL=https://kecdim.az` (secret) + `kapital-pay` default sətri (kod dəyişikliyi ayrıca, deploy Tusi/Apollo ilə). Test: `kapital-test@pro-tech.az` → `/checkout` → bank → `odenis-netice.html` | qayıdış `kecdim.az/odenis-netice.html?…` 302; DB-də order `paid`/test ledger | secret dəyərini köhnəyə qaytar (30 san) |
| 5 | 301 aktiv: CF `kecdim` qeydi proxied + Single Redirect (§2) | `curl -sI https://kecdim.pro-tech.az/bloq.html?x=1` → `301`, `location: https://kecdim.az/bloq.html?x=1`; `/` , `/privacy`, `/get?src=ig`, `/sitemap.xml` eyni; redirect dövrü yox | qaydanı sil, proxied=false |
| 6 | Mağaza URL-ləri (Apollo): App Store privacy (appInfo), Support/Marketing (1.1.18 versiyasında), Play `contactWebsite` + Console-da privacy/data-safety URL-i | ASC API-dan geri oxu; Play `edits.details` oxu | köhnə URL-lərlə geri yaz (301 işlədiyi üçün hər ikisi işləyir) |
| 7 | Hostinq təmizliyi: `kecdim-web` əsas branch-i `kecdim.az`-a keçir (merge `feat/kecdim-az`, `CNAME` yalnız C variantında dəyişir) | GH Pages build yaşıl, 200 | git revert |
| 8 | Tətbiq 1.1.19: domen sabitləri yeni domenə (bax §5) | `flutter test`, real cihazda Settings→Məxfilik, referal paylaşması | 1.1.18 işləməyə davam edir (301) |
| 9 | Google: Search Console-da `kecdim.az` property (DNS TXT, CF-də), sitemap göndər, `GSC_SITE` yenilə, GA4 stream URL; köhnə property üçün «Change of address» (mövcud olub-olmadığı yoxlanmayıb, bax «Yoxlanmayıb»); Bing/IndexNow ping | GSC «Coverage», URL Inspection → «Google-selected canonical» = kecdim.az | — |
| 10 | Admin (ixtiyari): Vercel-də `admin.kecdim.az`, CNAME; köhnə `admin.kecdim.pro-tech.az` qalır | login 200, chunk-lar 200 | domeni sil |
| 11 | IG bio linki, `get-qr.svg` yenilə, brif/listinq mətnləri, banner `tpl.py` yenidən render | əl ilə | — |

Sıra qaydası: **301 (5) və tətbiq (8) heç vaxt yeni domen canlı və yoxlanılmamış açılmır (1-2).** Kapital (4) saytın yeni domendə tam işlədiyi və bank razılığı alındığı andan sonra.

---

## 4. Risklər

| # | Risk | Ağırlıq | Tədbir |
|---|---|---|---|
| R1 | GitHub Pages tək domen: `CNAME` dəyişəndə köhnə domen 404, yeni sertifikat gecikir | yüksək | §2 A/B variantı; C yalnız `--resolve` testindən sonra |
| R2 | Kapital terminalı «WWW.KECDIM.PRO-TECH.AZ» adı ilə qeydiyyatlıdır; bank saytın uyğunluğunu (privacy/terms/odenis səhifələri, merchant domeni) yoxlaya və ödənişi blokla(ya) bilər | yüksək | Yeni domendə ödənişi açmazdan əvvəl bankdan yazılı təsdiq, `kapital-pay` test sifarişi. Təsdiq gəlməyibsə addım 4 gözləyir, `plus.html` yalnız köhnə `SITE`-i işlədir (301 isə /plus.html-i yeni domenə atacağı üçün əvvəlcə bankı həll et, sonra 301 aç) |
| R3 | Köhnə tətbiq versiyaları (1.1.15-1.1.18) və paylaşılmış referal linkləri köhnə domenə gedir | orta | 301 ≥12 ay; `?ref=` query-si saxlanır (addım 5 testi) |
| R4 | Supabase `site_url` dəyişəndə köhnə pending təsdiq linkləri köhnə `redirect_to` ilə gəlir | aşağı | `uri_allow_list`-dən köhnəni SİLMƏ |
| R5 | Sayt sessiyası (`localStorage`) origin dəyişəndə itir | aşağı | yalnız `plus.html` alıcıları; xəbərdarlıq kifayətdir |
| R6 | `blog-stats` GSC sorğusu `GSC_SITE`-ə bağlıdır (indi `pro-tech.az` domen property-sidir); yeni domen həmin property-də yoxdur → impressions/clicks boş qalar, admin «Bloq» hesabatı yanlış göstərə bilər | orta | `GSC_SITE` yeni property-yə (`sc-domain:kecdim.az`) keçir və servis hesabı həmin property-yə istifadəçi kimi əlavə olunur; hansı dəyərin saxlandığı OXUNMAYIB |
| R7 | SEO: sitemap/canonical keçidi + 301 dərhal reytinqi saxlamır (2-8 həftə oynama) | orta | canonical + 301 + yeni sitemap eyni gündə; köhnə sitemap qalsın ki, Google 301-ləri tapsın |
| R8 | E-poçt: `noreply@kecdim.pro-tech.az` göndərici qalırsa, köhnə domenin DNS qeydlərini silmək OTP məktublarını öldürər | yüksək | Variant 1: `send.kecdim` MX/SPF + `resend._domainkey.kecdim` qeydləri SİLİNMƏZ; Variant 2 (yeni sender) ayrıca Resend verify tələb edir (Prometey §3.3) |
| R9 | Mağaza ekranlarında (şəkillərin içində) köhnə domen | aşağı | `tpl.py` render, növbəti mağaza buraxılışı |
| R10 | İş ilişməsi: `release/1.1.18` hazırda review/push-gate prosesindədir; domen sabitlərini onda dəyişmək build/review-nu pozar | orta | tətbiq dəyişikliyi YALNIZ 1.1.19 (istifadəçi tələbi ilə uyğun) |

---

## 5. Kod dəyişiklikləri

### 5.1 `kecdim-web` — hazırdır (branch `feat/kecdim-az`, commit var, push/deploy YOX)
Bütün `kecdim.pro-tech.az` → `kecdim.az` (44 fayl, `CNAME` istisna). `info@pro-tech.az` və `https://pro-tech.az` toxunulmayıb. Yoxlama:
- `grep -rIl kecdim.pro-tech.az` → yalnız `CNAME` (+ bu plan və Prometey sənədi).
- Bütün səhifələrdə canonical `https://kecdim.az/…` (skript, istisna: `get/confirmed/support/odenis-netice`-də canonical yoxdur/ayrıdır).
- `build.py --post` təmiz surətdə işlədi: köhnə domen geri qayıtmadı; sitemap yalnız `lastmod` tarixini yeniləyir.
- **`CNAME` bu branch-də dəyişdirilməyib: branch əsas branch-ə qarışsa köhnə domendə sayt öz-özünə pozulmasın.** Merge anı: hosting variantına görə (§2).
- Əlavə: branch merge olunsa və köhnə domen GH Pages-dən verilməyə davam edərsə, canonical `kecdim.az`-a baxacaq (kecdim.az hələ canlı deyilsə SEO ziyanı!) → bu branch yalnız addım 1-2 TAMAMLANANDAN sonra merge/deploy olunur.

### 5.2 Tətbiq — plan (1.1.19, indi toxunulmur)
Yeni fayl `lib/core/config/site_config.dart`:
```dart
const kSiteHost = 'kecdim.az';
const kSiteUrl = 'https://$kSiteHost/';
const kPrivacyUrl = '${kSiteUrl}privacy.html';
const kTermsUrl = '${kSiteUrl}terms.html';
const kSupportUrl = '${kSiteUrl}support.html';
const kBlogUrl = '${kSiteUrl}bloq.html';
const kSupportEmail = 'info@pro-tech.az';   // domen dəyişsə də qalır
```
Dəyişəcək 5 yer: `settings_screen.dart:15-16`, `plus_screen.dart:24,33`, `blog_screen.dart:68,79` (mətn `$kSiteHost — imtahan qaydaları…`), `referral_share.dart:10`. Testlər: `signup_growth_test.dart:45-46`, `features_1118_widget_test.dart:78,106`, `plus_cancel_note_test.dart` (e-poçt dəyişmir). Qayda: 1.1.19-da bu sabitlərdən başqa yerdə domen sətri yazılmasın (`grep -rn "https://kecdim" lib` təkcə `site_config.dart`-da cavab verməlidir).

### 5.3 Supabase — plan
- `kapital-pay/index.ts:37` default `https://kecdim.az` (env secret ilə birlikdə, addım 4).
- Yeni miqrasiya (`integrations` cədvəlində `smtp`/`ga4` etiketləri), köhnə miqrasiyalara toxunma.
- Auth PATCH (addım 3).

---

## 6. Ümumi rollback

1. Redirect: CF qaydasını sil, `kecdim` proxied=false (≤1 dəq, DNS TTL-dən asılı).
2. Auth: `site_url`/`uri_allow_list` addım-0 nüsxəsinə PATCH.
3. `KECDIM_SITE_URL` köhnə dəyərə.
4. Sayt: `CNAME`/repo geri (C), ya da köhnə repo heç toxunulmadığı üçün (A) heç nə.
5. Köhnə domen 12 ay silinmir. DNS qeydləri silinmir.

---

## Yoxlanmayıb

- `kecdim.az` sahibi, registrar, bitmə tarixi (whois əlçatmazdır; Turan registrar panelindən).
- Kapital Bank-ın sayt adı/domen tələbi (R2): bank razılığı və yeni domendə test ödənişi.
- `KECDIM_SITE_URL` və `GSC_SITE` secret-lərinin cari dəyərləri (yalnız adlar görünür).
- Play Console-da Privacy Policy URL və Data Safety «hesab silmə URL-i» (API ilə oxunmur).
- ASC-də 1.1.18 versiyası hələ yaradılmayıb; support/marketing URL-ləri oradan dəyişəcək.
- GitHub Pages-də `kecdim.az` sertifikatının verilmə vaxtı və ikinci repo yaratma icazəsi (A variantı); B variantının uzantısız URL rewrite-ı.
- Search Console «Change of address» aləti `kecdim.pro-tech.az` (subdomen) → `kecdim.az` üçün mövcuddur ya yox.
- Heç bir canlı sistemdə dəyişiklik edilməyib; yeni domendə end-to-end test aparılmayıb (domen hələ DNS qeydsizdir).
- `flutter test` / tətbiq kodu bu iş çərçivəsində dəyişdirilmədiyi üçün işlədilməyib.
