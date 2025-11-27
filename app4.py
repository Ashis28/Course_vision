# zip_inspector_big_images.py
import streamlit as st
from pathlib import Path
import zipfile, io
from PIL import Image

# -------- CONFIG (change if needed) --------
ROOT = Path(r"C:\Users\ashis\Documents\NovWork\solve3\data")
OUT_BASE = Path(r"C:\Users\ashis\Documents\NovWork\solve3")
ACCEPT_DIR = OUT_BASE / "accepted"
REJECT_DIR = OUT_BASE / "reject"

BIG_WIDTH = 560         # large image width (px)
IMAGES_PER_ROW = 3      # 2 or 3 per row as requested
# ------------------------

ACCEPT_DIR.mkdir(parents=True, exist_ok=True)
REJECT_DIR.mkdir(parents=True, exist_ok=True)
st.set_page_config(page_title="Zip Inspector (Large Images)", layout="wide")

# ---------- helpers ----------
def list_zips(root): return sorted([p for p in root.glob("*.zip")])
def pick_relevant_names(zf):
    names = [n for n in zf.namelist() if not n.endswith("/")]
    jsons = [n for n in names if n.lower().endswith(".json")]
    imgs  = [n for n in names if n.lower().endswith((".png", ".jpg", ".jpeg"))]
    inputs  = [n for n in imgs if "_out" not in Path(n).name.lower()]
    outputs = [n for n in imgs if "_out" in Path(n).name.lower()]
    if not outputs:
        outputs = [n for n in imgs if "out" in Path(n).stem.lower() and n not in inputs]
    return jsons, inputs, outputs

def save_files_from_zip(zpath, zf, names, target_folder):
    target_folder.mkdir(parents=True, exist_ok=True)
    collisions = []
    for name in names:
        fname = Path(name).name
        out_path = target_folder / fname
        if out_path.exists():
            collisions.append(str(out_path))
            print(f"collision: {out_path} already exists; skipping")
            continue
        out_path.write_bytes(zf.read(name))
    return collisions

def pil_from_bytes(b):
    try:
        return Image.open(io.BytesIO(b)).convert("RGB")
    except Exception:
        return None

def safe_rerun():
    try: st.rerun()
    except Exception:
        try: st.experimental_rerun()
        except Exception: pass

# ---------- session init ----------
if "zip_list" not in st.session_state: st.session_state.zip_list = list_zips(ROOT)
if "idx" not in st.session_state: st.session_state.idx = 0
if "accepted" not in st.session_state: st.session_state.accepted = 0
if "rejected" not in st.session_state: st.session_state.rejected = 0

zip_list = st.session_state.zip_list
total = len(zip_list)
processed = st.session_state.accepted + st.session_state.rejected
accuracy = (st.session_state.accepted / processed * 100) if processed else 0.0

# ---------- Top metrics row ----------
mcols = st.columns([1,1,1,1,1])
mcols[0].metric("Total zips", total)
mcols[1].metric("Processed", processed)
mcols[2].metric("Accepted", st.session_state.accepted)
mcols[3].metric("Rejected", st.session_state.rejected)
mcols[4].metric("Accuracy (%)", f"{accuracy:.1f}")

if total == 0:
    st.warning(f"No .zip files found in {ROOT}")
    st.stop()

# clamp idx
if st.session_state.idx >= total:
    st.info("No more zips to process.")
    st.stop()

curr_idx = st.session_state.idx
current_zip = zip_list[curr_idx]

# ---------- title + small counts ----------
title_row, spacer = st.columns([7,1])
with title_row:
    st.subheader(f"[{curr_idx+1}/{total}] {current_zip.name}")

# ---------- open zip and show images ----------
with zipfile.ZipFile(current_zip) as zf:
    jsons, inputs, outputs = pick_relevant_names(zf)

    counts_row = st.columns([1,1,1,6])
    counts_row[0].write(f"**JSON:** {len(jsons)}")
    counts_row[1].write(f"**Inputs:** {len(inputs)}")
    counts_row[2].write(f"**Outputs:** {len(outputs)}")

    # Main layout: left=inputs, middle=actions, right=outputs
    left_col, middle_col, right_col = st.columns([3, 1, 3])

    # LEFT: Inputs displayed big, IMAGES_PER_ROW side-by-side
    with left_col:
        st.markdown("### Input images")
        if inputs:
            # build rows of columns; ensure at most IMAGES_PER_ROW columns
            cols = st.columns(IMAGES_PER_ROW)
            for i, name in enumerate(inputs):
                col = cols[i % IMAGES_PER_ROW]
                b = zf.read(name)
                pil = pil_from_bytes(b)
                if pil:
                    col.image(pil, caption=Path(name).name, width=BIG_WIDTH)
                else:
                    col.text(Path(name).name)
        else:
            st.info("No input images found.")

    # RIGHT: Outputs big
    with right_col:
        st.markdown("### Output images")
        if outputs:
            cols = st.columns(IMAGES_PER_ROW)
            for i, name in enumerate(outputs):
                col = cols[i % IMAGES_PER_ROW]
                b = zf.read(name)
                pil = pil_from_bytes(b)
                if pil:
                    col.image(pil, caption=Path(name).name, width=BIG_WIDTH)
                else:
                    col.text(Path(name).name)
        else:
            st.info("No output images found.")

    # MIDDLE: Place buttons directly under images (add vertical space to align)
    with middle_col:
        st.write("")  # spacing so buttons sit under thumbnails
        st.write("")
        st.write("")
        st.markdown("### Actions")
        if st.button("✅ Accept", key=f"acc_{curr_idx}"):
            names_to_save = jsons + inputs + outputs
            collisions = save_files_from_zip(current_zip, zf, names_to_save, ACCEPT_DIR / current_zip.stem)
            st.session_state.accepted += 1
            st.session_state.idx += 1
            if collisions:
                st.warning(f"Collisions (skipped): {len(collisions)} — see console for paths")
            safe_rerun()

        if st.button("❌ Reject", key=f"rej_{curr_idx}"):
            names_to_save = jsons + inputs + outputs
            collisions = save_files_from_zip(current_zip, zf, names_to_save, REJECT_DIR / current_zip.stem)
            st.session_state.rejected += 1
            st.session_state.idx += 1
            if collisions:
                st.warning(f"Collisions (skipped): {len(collisions)} — see console for paths")
            safe_rerun()

        if st.button("→ Skip", key=f"skip_{curr_idx}"):
            st.session_state.idx += 1
            safe_rerun()

st.caption("Big images shown. Buttons below images. JSON hidden. Original zip kept. Collisions printed to console and skipped.")
