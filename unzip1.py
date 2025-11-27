from pathlib import Path
import zipfile

ROOT = Path(r"C:\Users\ashis\Documents\NovWork\solve2\data")
OUT_ROOT = Path(r"C:\Users\ashis\Documents\NovWork\solve2\extracted")

OUT_ROOT.mkdir(parents=True, exist_ok=True)

for zpath in ROOT.glob("*.zip"):
    with zipfile.ZipFile(zpath) as zf:
        names = zf.namelist()
        jsons  = [n for n in names if n.lower().endswith(".json")]
        imgs   = [n for n in names if n.lower().endswith((".png", ".jpg", ".jpeg"))]
        inputs = [n for n in imgs if "_out" not in Path(n).name.lower()]
        outputs= [n for n in imgs if "_out" in Path(n).name.lower()]

        target = OUT_ROOT / zpath.stem
        target.mkdir(parents=True, exist_ok=True)

        for name in jsons + inputs + outputs:
            data = zf.read(name)                     # read from zip (in-memory)
            (target / Path(name).name).write_bytes(data)  # save using just the filename

    print(f"extracted: {zpath.name} -> {target}")
