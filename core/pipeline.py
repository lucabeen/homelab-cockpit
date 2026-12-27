#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
pipeline.py — paperless-sidecar: Beleg-Aufhueschung + Kompression (P4, Ben-Spec 12.12.).

Aufruf (im Container, Shared-Mount /data):
  python /app/pipeline.py <in> <out> [--raw]
  in/out = Pfade unter /data, z. B. /data/incoming/x.jpg -> /data/outbox/x.pdf

Regeln (Ben-Spec):
  1. Digital-PDF-Schutz (PyMuPDF): >= 50 % der Seiten mit Textlayer (>= 50 Zeichen)
     -> Dokument gilt als digital -> UNANGETASTET kopiert.
  2. Kamera-Scan: OpenCV Background-Division (cv2.divide gegen grossflaecheige
     Hintergrund-Schaetzung, sigma=25) — Niveau-Erhaltung, KEIN hartes S/W.
  3. KB-pro-Seite > 400 -> Ghostscript-Kompression (/ebook, 200dpi); Uebernahme
     nur bei >= 20 % Ersparnis, sonst beautified Version behalten.
  4. --raw: alles uebersprungen (PDF = Originalbytes; Bild = unverarbeitet als
     PDF gewrappt).
Verdict: stdout = 1 JSON-Zeile {"kind","pages","in_bytes","out_bytes","ratio","action","note"}
Exit: 0 ok | 2 Fehler (Input bleibt liegen, Sweep verschiebt nach failed/).
"""
import sys, os, json, math, shutil, subprocess, tempfile

KB_PAGE  = 400 * 1024
SAVE_MIN = 0.20
TEXT_MIN = 50
DPI      = 300
JPEG_Q   = 88

def emit(kind, pages=0, in_bytes=0, out_bytes=0, action="", note=""):
    print(json.dumps({"kind": kind, "pages": pages, "in_bytes": in_bytes,
                      "out_bytes": out_bytes,
                      "ratio": (round(out_bytes / in_bytes, 3) if in_bytes else None),
                      "action": action, "note": note}, ensure_ascii=False))

def count_pages(path):
    import fitz
    d = fitz.open(path)
    n = len(d)
    d.close()
    return n

def gray_clean(gray):
    """OpenCV Background-Division (Ben-Spec): Niveau-Erhaltend, kein hartes S/W."""
    import cv2
    bg = cv2.GaussianBlur(gray, (0, 0), sigmaX=25)
    return cv2.divide(gray, bg, scale=255)

def pdf_scan_to_pdf(src, dst):
    """Kamera-Scan-PDF: je Seite Render -> Background-Division -> JPEG -> neues PDF."""
    import fitz, cv2, numpy as np
    src_d = fitz.open(src)
    n = len(src_d)
    out_d = fitz.open()
    tmpdir = tempfile.mkdtemp(prefix="sidecar_")
    try:
        for pno in range(n):
            page = src_d[pno]
            pix = page.get_pixmap(dpi=DPI)
            arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
            if pix.n >= 3:
                r = arr[:, :, 0].astype(np.int16)
                g = arr[:, :, 1].astype(np.int16)
                b = arr[:, :, 2].astype(np.int16)
                gray = (0.299 * r + 0.587 * g + 0.114 * b).astype(np.uint8)
            else:
                gray = arr[:, :, 0].copy()
            clean = gray_clean(gray)
            tmp = os.path.join(tmpdir, "p%d.jpg" % pno)
            cv2.imwrite(tmp, clean, [cv2.IMWRITE_JPEG_QUALITY, JPEG_Q])
            npage = out_d.new_page(width=page.rect.width, height=page.rect.height)
            npage.insert_image(fitz.Rect(0, 0, page.rect.width, page.rect.height), filename=tmp)
        out_d.save(dst, garbage=3, deflate=True)
    finally:
        out_d.close()
        src_d.close()
        shutil.rmtree(tmpdir, ignore_errors=True)
    return n

def img_to_pdf(src, dst, clean=True):
    import fitz, cv2
    im = cv2.imread(src)
    if im is None:
        raise RuntimeError("cv2.imread fehlgeschlagen: %s" % src)
    h, w = im.shape[:2]
    tmp = None
    if clean:
        g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        im = gray_clean(g)
        tmp = os.path.join(tempfile.mkdtemp(prefix="sidecar_"), "img.jpg")
        cv2.imwrite(tmp, im, [cv2.IMWRITE_JPEG_QUALITY, JPEG_Q])
    else:
        tmp = src
    try:
        d = fitz.open()
        try:
            p = d.new_page(width=w * 72.0 / DPI, height=h * 72.0 / DPI)
            p.insert_image(fitz.Rect(0, 0, p.rect.width, p.rect.height), filename=tmp)
            d.save(dst, garbage=3, deflate=True)
        finally:
            d.close()
    finally:
        if tmp and tmp != src and os.path.exists(tmp):
            shutil.rmtree(os.path.dirname(tmp), ignore_errors=True)

def gs_compress(src, dst):
    r = subprocess.run(["gs", "-sDEVICE=pdfwrite", "-dCompatibilityLevel=1.5",
                        "-dPDFSETTINGS=/ebook", "-dNOPAUSE", "-dQUIET", "-dBATCH",
                        "-dColorImageResolution=200", "-dGrayImageResolution=200",
                        "-sOutputFile=%s" % dst, src],
                       capture_output=True, timeout=180)
    return r.returncode == 0 and os.path.exists(dst) and os.path.getsize(dst) > 0

def main():
    a = sys.argv[1:]
    raw = "--raw" in a
    args = [x for x in a if not x.startswith("--")]
    if len(args) != 2:
        sys.stderr.write("usage: pipeline.py <in> <out> [--raw]\n")
        sys.exit(2)
    inp, outp = args
    if not os.path.exists(inp):
        emit("error", note="input fehlt: %s" % inp)
        sys.exit(2)
    in_bytes = os.path.getsize(inp)
    ext = os.path.splitext(inp)[1].lower()
    tmp_out = outp + ".tmp"
    try:
        # ---- 4) #raw: Original durchreichen ----
        if raw:
            if ext == ".pdf":
                shutil.copyfile(inp, outp)
                emit("raw", pages=count_pages(inp), in_bytes=in_bytes,
                     out_bytes=os.path.getsize(outp), action="copy")
            else:
                img_to_pdf(inp, outp, clean=False)
                emit("image_raw", pages=1, in_bytes=in_bytes,
                     out_bytes=os.path.getsize(outp), action="wrap_unprocessed")
            return
        # ---- 1) Digital-PDF-Schutz ----
        if ext == ".pdf":
            import fitz
            d = fitz.open(inp)
            n = len(d)
            with_text = sum(1 for p in d if len(p.get_text().strip()) >= TEXT_MIN)
            d.close()
            if with_text >= max(1, math.ceil(n * 0.5)):
                shutil.copyfile(inp, outp)
                emit("digital", pages=n, in_bytes=in_bytes, out_bytes=in_bytes,
                     action="copy_untouched")
                return
            pdf_scan_to_pdf(inp, tmp_out)
            kind, pages = "scan", pdf_scan_to_pdf.__name__ and n
        else:
            img_to_pdf(inp, tmp_out, clean=True)
            kind, pages = "image", 1
        out_bytes = os.path.getsize(tmp_out)
        action = "beautify"
        # ---- 3) KB-pro-Seite-Check (> 400 KB: gs nur bei >= 20 % Ersparnis) ----
        if pages and out_bytes / pages > KB_PAGE:
            gs_tmp = tmp_out + ".gs"
            if gs_compress(tmp_out, gs_tmp):
                gs_size = os.path.getsize(gs_tmp)
                if gs_size < out_bytes * (1 - SAVE_MIN):
                    shutil.move(gs_tmp, tmp_out)
                    out_bytes = gs_size
                    action = "beautify+gs"
                else:
                    os.remove(gs_tmp)
                    action = "beautify (gs < 20 %)"
            else:
                action = "beautify (gs failed)"
        shutil.move(tmp_out, outp)
        emit(kind, pages=pages, in_bytes=in_bytes, out_bytes=out_bytes, action=action)
    except SystemExit:
        raise
    except Exception as exc:
        emit("error", in_bytes=in_bytes, note="%s: %s" % (type(exc).__name__, str(exc)[:180]))
        sys.exit(2)

if __name__ == "__main__":
    main()
# ── S2 (27.12.): n8n -> core (Leitplanken: bestehende Anbindungen nur registrieren) ──
# Referenz-Export: /opt/homelab/n8n-workflows/workflows_all_20261227.json (6 Workflows):
# 1) Paperless | KI-Trigger (Schedule 4min): Docs > id 819, content>=50 -> /ki-ocr
# 2) Paperless | KI-Verarbeitung: LLM qwen-workhorse -> Metadaten+Beleg -> Paperless-PATCH, NocoDB receipts/items
# 3) Dump | #Dump-Zone -> NocoDB: /dump-zone (chat -1006070495384, thread 1054)
# 4) Paperless | Dokumentensuche: /paperless-search
# 5) Bruecke | Minimal-Test (TTS Nest Hub)
# 6) Prio-3 | Kanban-Leerlauf: Gate orchestration_state -> NocoDB-Karte -> dispatch_queue (idem kanban:<id>)
# Portierung nach core/pipeline.py laeuft schrittweise; n8n bleibt aktiv bis S7-Verifikation.
