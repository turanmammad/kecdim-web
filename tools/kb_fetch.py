#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Bilik bazası (Faza 2) üçün canlı DB-dən YALNIZ OXUMA snapshot-ı → tools/kb_data.json.

🔴 Heç bir yazma yoxdur: tranzaksiya `readonly=True`, yalnız SELECT. Açar/parol çap olunmur —
bağlantı köməkçisi `/tmp/kapply/run.py`-dəndir (psycopg2, ~/projects/kecdim-supabase/.env).
Sayt build-i DB-yə toxunmur — `kb_pages.py` bu JSON-u oxuyur; tarix JSON-da `fetched_at`.

Açıq nümunə qaydaları (Turan, 02.12.2026):
  • ARTİ mənşəli suallar (source_note-da ARTİ/ARTI/arti.edu.az) və `signs_autogen_v1` DƏRC OLUNMUR;
  • üçüncü tərəf mətni (Microsoft Support) dərc olunmur;
  • sabit seçim: md5(id) sırası ilə (URL/məzmun hər build-də eyni qalır);
  • bank ≥25 aktiv sual olan mövzular; nümunə = ən çox 4 sual (ümumi açıq pay bankın 10%-ni keçməməlidir).
"""
import datetime as dt
import hashlib
import importlib.util
import json
import os
import re
import struct
import urllib.request
from pathlib import Path

R = Path(__file__).resolve().parent.parent
RUN = Path(os.environ.get("KAPPLY_RUN", "/tmp/kapply/run.py"))
MIN_TOPIC_Q = 25
SAMPLES_PER_TOPIC = 4
EXAM_SLUG = {"driving": "surucululuk-dyp", "civil_service": "dovlet-qulluqu", "miq": "miq", "masters": "magistratura",
             "sertifikasiya": "sertifikasiya", "buraxilis": "buraxilis", "taxi": "taksi", "ielts": "ielts",
             "toefl": "toefl", "yos": "tr-yos"}   # `tomer` aktiv deyil → səhifə yoxdur

_AZ = str.maketrans({"ə": "e", "Ə": "e", "ı": "i", "İ": "i", "I": "i", "ö": "o", "Ö": "o", "ü": "u", "Ü": "u",
                     "ç": "c", "Ç": "c", "ş": "s", "Ş": "s", "ğ": "g", "Ğ": "g"})


def slugify(t: str) -> str:
    t = t.translate(_AZ).lower()
    t = re.sub(r"[^a-z0-9]+", "-", t).strip("-")
    return t


def is_arti(note: str) -> bool:
    n = (note or "").translate(str.maketrans({"İ": "I", "ı": "i"})).upper()
    return bool(re.search(r"\bARTI\b", n)) or "ARTI.EDU" in n


def png_size(url: str):
    try:
        req = urllib.request.Request(url, headers={"Range": "bytes=0-31", "User-Agent": "kecdim-kb/1"})
        b = urllib.request.urlopen(req, timeout=20).read(32)
        if b[:8] == b"\x89PNG\r\n\x1a\n":
            return struct.unpack(">II", b[16:24])
        if b[:6] in (b"GIF87a", b"GIF89a"):
            return struct.unpack("<HH", b[6:10])
    except Exception:
        pass
    return None


def main():
    spec = importlib.util.spec_from_file_location("kapply_run", RUN)
    run = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(run)
    c = run.conn()
    c.set_session(readonly=True)
    cur = c.cursor()

    def q(sql, args=None):
        cur.execute(sql, args or ())
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]

    signs = q("select code,title,category_slug,category_title,description,image_url,sort_order from road_signs "
              "where is_active order by sort_order, code")
    for s in signs:
        s["description"] = (s["description"] or "").strip()
        wh = png_size(s["image_url"]) if s.get("image_url") else None
        s["w"], s["h"] = (wh if wh else (None, None))
    pairs = q("select id,sign_a,sign_b,diff_text from sign_pairs where status='active' order by id")

    total_active = q("select count(*) n from questions where status='active'")[0]["n"]
    # mövzu → imtahan: variant və ya fənn üzərindən
    topics = q("""
      select t.id, t.title, t.sort_order,
             coalesce(v.exam_id, s.exam_id) exam_id, v.title variant_title, s.title subject_title
      from topics t
      left join exam_variants v on v.id=t.variant_id
      left join subjects s on s.id=t.subject_id
      where t.is_active""")
    exams = {e["id"]: e for e in q("select id,title,is_active from exams")}
    qs = q("select id,topic_id,body,options,correct,explanation,image_path,source_note,qtype,lang from questions "
           "where status='active'")
    by_topic = {}
    for r in qs:
        by_topic.setdefault(r["topic_id"], []).append(r)

    out_topics, open_total = [], 0
    for t in topics:
        ex = exams.get(t["exam_id"])
        if not ex or not ex["is_active"] or t["exam_id"] not in EXAM_SLUG:
            continue
        rows = by_topic.get(t["id"], [])
        n = len(rows)
        if n < MIN_TOPIC_Q:
            continue
        pool = []
        for r in rows:
            note = r["source_note"] or ""
            opts = r["options"] or []
            idx = (r["correct"] or {}).get("index") if isinstance(r["correct"], dict) else None
            if (is_arti(note) or note == "signs_autogen_v1" or "microsoft" in note.lower() or r["image_path"]
                    or r["qtype"] != "single" or r["lang"] != "az" or not isinstance(idx, int)
                    or not (2 <= len(opts) <= 6) or not (0 <= idx < len(opts))
                    or len((r["explanation"] or "").strip()) < 40 or re.search(r"şəkil|sxem|cədvəl|qrafik", r["body"], re.I)):
                continue
            pool.append(r)
        pool.sort(key=lambda r: hashlib.md5(str(r["id"]).encode()).hexdigest())
        pick = pool[:SAMPLES_PER_TOPIC]
        arti_n = sum(1 for r in rows if is_arti(r["source_note"] or ""))
        auto_n = sum(1 for r in rows if (r["source_note"] or "") == "signs_autogen_v1")
        out_topics.append({
            "id": str(t["id"]), "title": t["title"], "exam_id": t["exam_id"], "exam_slug": EXAM_SLUG[t["exam_id"]],
            "exam_title": ex["title"], "subject": t["subject_title"] or t["variant_title"], "n": n,
            "n_expl": sum(1 for r in rows if len((r["explanation"] or "").strip()) > 20),
            "n_arti": arti_n, "n_autogen": auto_n, "pool": len(pool), "slug": slugify(t["title"]),
            "samples": [{"id": str(r["id"]), "body": r["body"].strip(), "options": [str(o).strip() for o in r["options"]],
                         "correct": r["correct"]["index"], "explanation": r["explanation"].strip()} for r in pick]})
        open_total += len(pick)
    data = {"fetched_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"), "bank_active": total_active,
            "signs": signs, "pairs": pairs, "topics": out_topics, "open_samples_total": open_total,
            "min_topic_q": MIN_TOPIC_Q, "samples_per_topic": SAMPLES_PER_TOPIC}
    (R / "tools" / "kb_data.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"signs={len(signs)} (təsvirli {sum(1 for s in signs if s['description'])}) pairs={len(pairs)} "
          f"topics={len(out_topics)} open_samples={open_total} ({100*open_total/total_active:.1f}% of {total_active})")


if __name__ == "__main__":
    main()
