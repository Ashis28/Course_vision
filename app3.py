# zip_inspector_streamlit_nojson.py
import streamlit as st
from pathlib import Path
import zipfile, io, json
from PIL import Image

# -------- CONFIG (change if needed) --------
ROOT = Path(r"C:\Users\ashis\Documents\NovWork\solve3\data")  # where all .zip live
OUT_BASE = Path(r"C:\Users\ashis\Documents\NovWork\solve3")   # parent for accepted/ reject
ACCEPT_DIR = OUT_BASE / "accepted"
REJECT_DIR = OUT_BASE / "reject"
THUMB_WIDTH = 300   # thumbnail width in px for images
MAX_COLS = 4        # max columns per side
# ------------------------------------------

ACCEPT_DIR.mkdir(parents=True, exist_ok=True)
REJECT_DIR.mkdir(parents=True, exist_ok=True)

st.set_page_config(page_title="Zip Inspector", layout="wide")

# --------- Helpers ----------
def list_zips(root):
    return sorted([p for p in root.glob("*.zip")])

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
        data = zf.read(name)
        out_path.write_bytes(data)
    return collisions

def read_image_bytes_to_pil(b):
    try:
        return Image.open(io.BytesIO(b)).convert("RGB")
    except Exception:
        return None

def safe_rerun():
    try:
        st.rerun()
    except Exception:
        try:
            st.experimental_rerun()
        except Exception:
            pass

# --------- Session state init ----------
if "zip_list" not in st.session_state:
    st.session_state.zip_list = list_zips(ROOT)
if "idx" not in st.session_state:
    st.session_state.idx = 0
if "accepted" not in st.session_state:
    st.session_state.accepted = 0
if "rejected" not in st.session_state:
    st.session_state.rejected = 0

# derived
total_zips = len(st.session_state.zip_list)
processed = st.session_state.accepted + st.session_state.rejected
accuracy = (st.session_state.accepted / processed * 100) if processed else 0.0

# --------- UI Top bar (always visible) ----------
st.title("Zip Inspector — Accept / Reject (no JSON shown)")
top_left, top_right = st.columns([3, 1])

with top_left:
    st.markdown(f"**Data folder:** `{ROOT}`")
    if total_zips == 0:
        st.warning(f"No .zip files found in {ROOT}")
        st.stop()
    curr_idx = min(st.session_state.idx, total_zips - 1)
    current_zip = st.session_state.zip_list[curr_idx]
    st.subheader(f"[{curr_idx+1}/{total_zips}] {current_zip.name}")

with top_right:
    st.metric("Total zips", total_zips)
    st.metric("Processed", processed)
    st.metric("Accepted", st.session_state.accepted)
    st.metric("Rejected", st.session_state.rejected)
    st.metric("Accuracy (%)", f"{accuracy:.1f}")

if st.session_state.idx >= total_zips:
    st.info("No more zips to process.")
    st.stop()

# -------- Open current zip and select relevant files ----------
with zipfile.ZipFile(current_zip) as zf:
    jsons, inputs, outputs = pick_relevant_names(zf)

    # Show counts of found items (no JSON content)
    cols_info = st.columns([1,1,1])
    cols_info[0].write(f"**JSON files:** {len(jsons)}")
    cols_info[1].write(f"**Input images:** {len(inputs)}")
    cols_info[2].write(f"**Output images:** {len(outputs)}")

    # Layout: Inputs (left), Actions (middle), Outputs (right)
    col_inputs, col_actions, col_outputs = st.columns([2, 0.9, 2])

    # Inputs thumbnails (side-by-side row)
    with col_inputs:
        st.markdown("### Input images")
        if inputs:
            n = len(inputs)
            cols = st.columns(min(MAX_COLS, max(1, n)))
            for i, name in enumerate(inputs):
                col = cols[i % min(MAX_COLS, n)]
                b = zf.read(name)
                pil = read_image_bytes_to_pil(b)
                if pil:
                    col.image(pil, caption=Path(name).name, width=THUMB_WIDTH)
                else:
                    col.text(Path(name).name)
        else:
            st.info("No input images found.")

    # Actions
    with col_actions:
        st.markdown("### Actions")
        if st.button("✅ Accept", key="accept"):
            # Save JSON + inputs + outputs
            names_to_save = jsons + inputs + outputs
            collisions = save_files_from_zip(current_zip, zf, names_to_save, ACCEPT_DIR / current_zip.stem)
            st.session_state.accepted += 1
            st.session_state.idx += 1
            if collisions:
                st.warning(f"Collisions (skipped): {len(collisions)} — see console for paths")
            safe_rerun()

        if st.button("❌ Reject", key="reject"):
            names_to_save = jsons + inputs + outputs
            collisions = save_files_from_zip(current_zip, zf, names_to_save, REJECT_DIR / current_zip.stem)
            st.session_state.rejected += 1
            st.session_state.idx += 1
            if collisions:
                st.warning(f"Collisions (skipped): {len(collisions)} — see console for paths")
            safe_rerun()

        if st.button("→ Skip", key="skip"):
            st.session_state.idx += 1
            safe_rerun()

    # Outputs thumbnails (side-by-side row)
    with col_outputs:
        st.markdown("### Output images")
        if outputs:
            n = len(outputs)
            cols = st.columns(min(MAX_COLS, max(1, n)))
            for i, name in enumerate(outputs):
                col = cols[i % min(MAX_COLS, n)]
                b = zf.read(name)
                pil = read_image_bytes_to_pil(b)
                if pil:
                    col.image(pil, caption=Path(name).name, width=THUMB_WIDTH)
                else:
                    col.text(Path(name).name)
        else:
            st.info("No output images found.")

st.caption("Notes: JSON is not shown on the dashboard but continues to be saved on Accept/Reject. Original .zip kept. Collisions are printed to console and skipped.")
