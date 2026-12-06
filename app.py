# -*- coding: utf-8 -*-
"""
Auto Editor Foto Buku
Alur: Upload foto buku -> Input harga -> Generate -> Save/Download
Sampul buku TIDAK diubah: buku hanya dipotong (rembg) lalu ditempel ke background.
"""
import io
import os
import zipfile
import streamlit as st
from PIL import Image, ImageDraw, ImageFont, ImageFilter

# ---------------------------------------------------------------------------
# KONFIGURASI
# ---------------------------------------------------------------------------
BG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "background.jpg")
OUT_W, OUT_H = 1080, 1350          # rasio 4:5 untuk Instagram
BOOK_MAX_W, BOOK_MAX_H = 0.58, 0.62   # proporsi maks buku terhadap kanvas

FONT_CANDIDATES = [
    "fonts/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
]
FONT_PATH = next((f for f in FONT_CANDIDATES if os.path.exists(f)), None)


def get_font(size):
    if FONT_PATH:
        try:
            return ImageFont.truetype(FONT_PATH, size)
        except OSError:
            pass
    return ImageFont.load_default()


def remove_bg(image):
    """Potong background foto pakai rembg. Sampul buku = piksel asli, tidak diubah."""
    from rembg import remove
    result = remove(image.convert("RGBA"))
    return result


def compose(background_path, book_rgba, harga, akun, diskon_text, diskon_on):
    """Tempel buku ke background meja + overlay harga, watermark, stiker diskon."""
    # --- background: center-crop ke 4:5 lalu resize ---
    bg = Image.open(background_path).convert("RGB")
    ratio = OUT_W / OUT_H
    bw, bh = bg.size
    if bw / bh > ratio:
        nw = int(bh * ratio)
        bg = bg.crop(((bw - nw) // 2, 0, (bw - nw) // 2 + nw, bh))
    else:
        nh = int(bw / ratio)
        bg = bg.crop((0, (bh - nh) // 2, bw, (bh - nh) // 2 + nh))
    bg = bg.resize((OUT_W, OUT_H), Image.LANCZOS)
    canvas = bg.convert("RGBA")

    # --- skala buku proporsional ---
    bw_max, bh_max = int(OUT_W * BOOK_MAX_W), int(OUT_H * BOOK_MAX_H)
    scale = min(bw_max / book_rgba.width, bh_max / book_rgba.height)
    book = book_rgba.resize(
        (max(1, int(book_rgba.width * scale)), max(1, int(book_rgba.height * scale))),
        Image.LANCZOS,
    )
    x, y = int(OUT_W * 0.07), int(OUT_H * 0.14)

    # --- bayangan halus ---
    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    alpha = book.split()[3].point(lambda a: int(a * 0.45))
    black = Image.new("RGBA", book.size, (0, 0, 0, 255))
    black.putalpha(alpha)
    shadow.paste(black, (x + 12, y + 18), black)
    shadow = shadow.filter(ImageFilter.GaussianBlur(18))
    canvas = Image.alpha_composite(canvas, shadow)
    canvas.paste(book, (x, y), book)

    draw = ImageDraw.Draw(canvas)

    # --- stiker diskon: label putih miring di sudut kiri atas buku ---
    if diskon_on and diskon_text.strip():
        f = get_font(64)
        pad = 28
        tb = draw.textbbox((0, 0), diskon_text, font=f)
        tw, th = tb[2] - tb[0], tb[3] - tb[1]
        st = Image.new("RGBA", (tw + pad * 2, th + pad * 2), (0, 0, 0, 0))
        sd = ImageDraw.Draw(st)
        sd.rounded_rectangle([0, 0, st.width - 1, st.height - 1],
                             radius=14, fill=(255, 255, 255, 235))
        sd.text((pad - tb[0], pad - tb[1]), diskon_text, font=f, fill=(20, 20, 20, 255))
        st = st.rotate(8, expand=True, resample=Image.BICUBIC)
        canvas.paste(st, (x - 30, y - 40), st)

    # --- teks harga besar, putih + outline hitam ---
    harga_str = f"{int(harga):,}".replace(",", ".")
    f_price = get_font(120)
    tb = draw.textbbox((0, 0), harga_str, font=f_price)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    px, py = (OUT_W - tw) // 2, OUT_H - 230
    for dx, dy in [(-4, 0), (4, 0), (0, -4), (0, 4),
                   (-3, -3), (3, 3), (-3, 3), (3, -3)]:
        draw.text((px + dx, py + dy), harga_str, font=f_price, fill=(0, 0, 0, 255))
    draw.text((px, py), harga_str, font=f_price, fill=(255, 255, 255, 255))

    # --- watermark nama akun ---
    f_wm = get_font(40)
    draw.text((OUT_W // 2, OUT_H - 80), akun, font=f_wm, anchor="mm",
              fill=(255, 255, 255, 200), stroke_width=2, stroke_fill=(0, 0, 0, 180))

    return canvas.convert("RGB")


def to_jpg_bytes(image):
    buf = io.BytesIO()
    image.save(buf, format="JPEG", quality=92)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# UI STREAMLIT
# ---------------------------------------------------------------------------
st.set_page_config(page_title="Auto Editor Foto Buku", page_icon="📚", layout="centered")
st.title("📚 Auto Editor Foto Buku")
st.caption("Upload foto → input harga → generate → save. Sampul buku tidak diubah.")

if not os.path.exists(BG_PATH):
    st.error("File background.jpg tidak ditemukan. Letakkan background.jpg "
             "di folder yang sama dengan app.py")
    st.stop()
if FONT_PATH is None:
    st.warning("Font bold tidak ditemukan, teks memakai font default.")

with st.sidebar:
    st.header("⚙️ Pengaturan")
    akun = st.text_input("Nama akun (watermark)", value="@ibunbelanja")
    diskon_on = st.toggle("Tampilkan stiker diskon", value=True)
    diskon_text = st.text_input("Teks diskon", value="70%") if diskon_on else ""

st.header("1️⃣ Upload Foto Buku")
files = st.file_uploader("Pilih foto buku (bisa lebih dari satu)",
                         type=["jpg", "jpeg", "png"], accept_multiple_files=True)

st.header("2️⃣ Input Harga & Judul")
col1, col2 = st.columns(2)
with col1:
    harga = st.number_input("Harga (angka saja)", min_value=0, value=34500, step=500)
with col2:
    judul = st.text_input("Judul (untuk nama file)", value="buku")

st.header("3️⃣ Generate & Save")
if st.button("🚀 Generate", type="primary", use_container_width=True):
    if not files:
        st.warning("Upload minimal satu foto dulu ya.")
    else:
        results, zip_buf = [], io.BytesIO()
        with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
            for f in files:
                with st.spinner(f"Memproses {f.name} ..."):
                    cutout = remove_bg(Image.open(f))
                    final = compose(BG_PATH, cutout, harga, akun, diskon_text, diskon_on)
                jpg = to_jpg_bytes(final)
                fname = f"{judul}_{int(harga):,}".replace(",", ".") + ".jpg"
                results.append((f.name, fname, final, jpg))
                zf.writestr(fname, jpg)

        st.success(f"Selesai! {len(results)} foto teredit.")
        for orig, fname, img, jpg in results:
            st.image(img, caption=orig, use_container_width=True)
            st.download_button(f"💾 Download {fname}", data=jpg,
                               file_name=fname, mime="image/jpeg",
                               use_container_width=True)

        if len(results) > 1:
            st.download_button("💾 Download Semua (ZIP)", data=zip_buf.getvalue(),
                               file_name=f"{judul}_semua.zip", mime="application/zip",
                               use_container_width=True)
