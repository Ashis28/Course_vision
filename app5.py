# zip_inspector_store_options.py
import streamlit as st
from pathlib import Path
import zipfile, io, csv, os, tempfile, datetime
from PIL import Image

# ---------------- CONFIG ----------------
ROOT = Path(r"C:\Users\ashis\Documents\NovWork\solve3\data")   # where .zip live
OUT_BASE = Path(r"C:\Users\ashis\Documents\NovWork\solve3")    # parent for accepted/reject
ACCEPT_DIR = OUT_BASE / "accepted"
REJECT_DIR = OUT_BASE / "reject"

# If True, move original zip to processed_zips/<accepted|reject>/ ; otherwise keep original zip
ARCHIVE_ZIPS = False
PROCESSED_ZIPS_DIR = OUT_BASE / "processed_zips"

# small manifest to track actions (optional)
MANIFEST = OUT_BASE / "manifest.csv"
WRITE_MANIFEST = True

# UI image sizing
BIG_WIDTH = 520         # large image width
IMAGES_PER_ROW = 2      # how many big images per row (2 or 3)
# ----------------------------------------

# create dirs
ACCEPT_DIR.mkdir(parents=True, exist_ok=True)
REJECT_DIR.mkdir(parents=True, exist_ok=True)
if ARCHIVE_ZIPS:
    (PROCESSED_ZIPS_DIR / "accepted").mkdir(parents=True, exist_ok=True)
    (PROCESSED_ZIPS_DIR / "reject").mkdir(parents=True, exist_ok=True)

st.set_page_config(page_title="Zip Inspector (Store Options)", layout="wide")

# -------- helpers ----------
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

def atomic_write_bytes(path: Path, data: bytes):
    """Write bytes atomically (write to tmp then replace)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        # atomic replace
        os.replace(tmp_path, str(path))
    except Exception:
        # cleanup tmp on failure
        try:
            os.remove(tmp_path)
        except Exception:
            pass
        raise

def save_files_from_zip(zpath, zf, names, target_folder):
    """Save list of names from zf to target_folder. Returns list of collisions."""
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
        atomic_write_bytes(out_path, data)
    return collisions

def pil_from_bytes(b):
    try:
        return Image.open(io.BytesIO(b)).convert("RGB")
    except Exception:
        return None

def append_manifest(zip_stem, result, json_count, in_count, out_count):
    if not WRITE_MANIFEST:
        return
    headers = ["timestamp", "zip_stem", "result", "json_count", "inputs", "outputs"]
    row = [datetime.datetime.now().isoformat(), zip_stem, result, str(json_count), str(in_count), str(out_count)]
    first = not MANIFEST.exists()
    with MANIFEST.open("a", newline="") as f:
        writer = csv.writer(f)
        if first:
            writer.writerow(headers)
        writer.writerow(row)

def move_zip_to_processed(zpath: Path, result: str):
    """
    Move original zip into processed_zips/<result>/ directory.
    result should be 'accepted' or 'reject'
    """
    dest_dir = PROCESSED_ZIPS_DIR / ("accepted" if result == "accepted" else "reject")
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / zpath.name
    if dest.exists():
        # print and skip moving
        print(f"ZIP collision on move: {dest} exists; leaving original in place")
        return False
    os.replace(str(zpath), str(dest))
    return True

def safe_rerun():
    try: st.rerun()
    except Exception:
        try: st.experimental_rerun()
        except Exception: pass

# -------- session state ----------
if "zip_list" not in st.session_state:
    st.session_state.zip_list = list_zips(ROOT)
if "idx" not in st.session_state:
    st.session_state.idx = 0
if "accepted" not in st.session_state:
    st.session_state.accepted = 0
if "rejected" not in st.session_state:
    st.session_state.rejected = 0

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

    # Only show first TWO for clean comparison
    inputs_to_show = inputs[:2]
    outputs_to_show = outputs[:2]

    # Layout: Inputs (left), Actions (middle), Outputs (right)
    left_col, middle_col, right_col = st.columns([3, 1, 3])

    # ----- INPUT SIDE -----
    with left_col:
        st.markdown("### Input Images (Top 2)")
        if inputs_to_show:
            for name in inputs_to_show:
                b = zf.read(name)
                pil = pil_from_bytes(b)
                if pil:
                    st.image(
                        pil,
                        caption=f"Input: {Path(name).name}",
                        use_container_width=True  # large clean width
                    )
                    st.write("---")
                else:
                    st.text(Path(name).name)
        else:
            st.info("No input images found.")

    # ----- OUTPUT SIDE -----
    with right_col:
        st.markdown("### Output Images (Top 2)")
        if outputs_to_show:
            for name in outputs_to_show:
                b = zf.read(name)
                pil = pil_from_bytes(b)
                if pil:
                    st.image(
                        pil,
                        caption=f"Output: {Path(name).name}",
                        use_container_width=True
                    )
                    st.write("---")
                else:
                    st.text(Path(name).name)
        else:
            st.info("No output images found.")

    # ----- ACTION BUTTONS -----
    with middle_col:
        st.markdown("### Actions")
        st.write("")
        st.write("")

        # Accept
        if st.button("✅ Accept", key=f"acc_{curr_idx}", use_container_width=True):
            names_to_save = jsons + inputs + outputs
            collisions = save_files_from_zip(current_zip, zf, names_to_save, ACCEPT_DIR / current_zip.stem)
            st.session_state.accepted += 1
            st.session_state.idx += 1
            append_manifest(current_zip.stem, "accepted", len(jsons), len(inputs), len(outputs))
            if ARCHIVE_ZIPS:
                moved = move_zip_to_processed(current_zip, "accepted")
                if moved:
                    st.session_state.zip_list = list_zips(ROOT)
            if collisions:
                st.warning(f"Skipped existing files: {len(collisions)}")
            safe_rerun()

        # Reject
        if st.button("❌ Reject", key=f"rej_{curr_idx}", use_container_width=True):
            names_to_save = jsons + inputs + outputs
            collisions = save_files_from_zip(current_zip, zf, names_to_save, REJECT_DIR / current_zip.stem)
            st.session_state.rejected += 1
            st.session_state.idx += 1
            append_manifest(current_zip.stem, "reject", len(jsons), len(inputs), len(outputs))
            if ARCHIVE_ZIPS:
                moved = move_zip_to_processed(current_zip, "reject")
                if moved:
                    st.session_state.zip_list = list_zips(ROOT)
            if collisions:
                st.warning(f"Skipped existing files: {len(collisions)}")
            safe_rerun()

        # Skip
        if st.button("➡ Skip", key=f"skip_{curr_idx}", use_container_width=True):
            st.session_state.idx += 1
            safe_rerun()
