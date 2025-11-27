# zip_inspector.py
import streamlit as st
from pathlib import Path
import zipfile, io, json

# -------- CONFIG (change if needed) --------
ROOT = Path(r"C:\Users\ashis\Documents\NovWork\solve3\data")  # where all .zip live
OUT_BASE = Path(r"C:\Users\ashis\Documents\NovWork\solve3")   # parent for accepted/ reject
ACCEPT_DIR = OUT_BASE / "accepted"
REJECT_DIR = OUT_BASE / "reject"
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
    # If outputs not found by pattern, optionally attempt names with 'out' substring:
    if not outputs:
        outputs = [n for n in imgs if "out" in Path(n).stem.lower() and n not in inputs]
    return jsons, inputs, outputs

def save_files_from_zip(zpath, zf, names, target_folder):
    target_folder.mkdir(parents=True, exist_ok=True)
    for name in names:
        fname = Path(name).name
        out_path = target_folder / fname
        if out_path.exists():
            # print collision as requested and skip overwrite
            print(f"collision: {out_path} already exists; skipping")
            continue
        data = zf.read(name)
        out_path.write_bytes(data)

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

# --------- UI ----------
st.title("Zip Inspector — Accept / Reject")
st.markdown(f"**Data folder:** `{ROOT}`")
col1, col2 = st.columns([2, 1])

with col2:
    st.metric("Total zips", total_zips)
    st.metric("Processed", processed)
    st.metric("Accepted", st.session_state.accepted)
    st.metric("Rejected", st.session_state.rejected)
    st.metric("Accuracy (%)", f"{accuracy:.1f}")

if total_zips == 0:
    st.warning(f"No .zip files found in {ROOT}")
    st.stop()

# clamp idx
if st.session_state.idx >= total_zips:
    st.info("No more zips to process.")
    st.stop()

current_zip = st.session_state.zip_list[st.session_state.idx]
st.subheader(f"[{st.session_state.idx+1}/{total_zips}] {current_zip.name}")

# open zip and get relevant files
with zipfile.ZipFile(current_zip) as zf:
    jsons, inputs, outputs = pick_relevant_names(zf)

    # show JSON (first one) and counts
    with col1:
        st.markdown("### JSON / Metadata")
        if jsons:
            try:
                jdata = zf.read(jsons[0]).decode("utf-8")
                try:
                    st.json(json.loads(jdata))
                except Exception:
                    st.text(jdata)
            except Exception as e:
                st.error(f"Failed to read JSON: {e}")
        else:
            st.info("No JSON found in this zip.")

        # Images
        st.markdown("### Input images")
        if inputs:
            for n in inputs:
                b = zf.read(n)
                st.image(io.BytesIO(b), caption=Path(n).name, use_column_width=True)
        else:
            st.info("No input images found.")

        st.markdown("### Output images")
        if outputs:
            for n in outputs:
                b = zf.read(n)
                st.image(io.BytesIO(b), caption=Path(n).name, use_column_width=True)
        else:
            st.info("No output images found.")

    # Action buttons
    st.markdown("---")
    col_accept, col_reject, col_skip = st.columns(3)
    with col_accept:
        if st.button("✅ Accept"):
            # save relevant files into accepted/<zip_stem>/
            target = ACCEPT_DIR / current_zip.stem
            names_to_save = jsons + inputs + outputs
            save_files_from_zip(current_zip, zf, names_to_save, target)
            st.session_state.accepted += 1
            st.session_state.idx += 1
            st.experimental_rerun()

    with col_reject:
        if st.button("❌ Reject"):
            target = REJECT_DIR / current_zip.stem
            names_to_save = jsons + inputs + outputs
            save_files_from_zip(current_zip, zf, names_to_save, target)
            st.session_state.rejected += 1
            st.session_state.idx += 1
            st.experimental_rerun()

    with col_skip:
        if st.button("→ Skip (process later)"):
            st.session_state.idx += 1
            st.experimental_rerun()

# Footer note
st.caption("Notes: unrelated files are ignored. Original .zip kept. Collisions are printed to console and skipped.")
