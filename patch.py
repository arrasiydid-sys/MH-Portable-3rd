import re, pathlib
from PIL import Image

root = pathlib.Path("ppsspp/android")

def replace(text, old, new):
    assert old in text, "Kode PPSSPP berubah, tidak ketemu: " + old
    return text.replace(old, new, 1)

# 1. Langsung ke game, Exit langsung keluar
p = root / "src/org/ppsspp/ppsspp/PpssppActivity.java"
s = p.read_text()
s = replace(s, "String shortcut = overrideShortcutParam == null ? shortcutParam : overrideShortcutParam;",
    'String game = extStorageDir + "/MHP3rd/game.iso";\n'
    '\t\tString shortcut = new File(game).canRead() ? "--pause-menu-exit \\"" + game + "\\"" : "";')
s = replace(s, "takeOver();",
    "takeOver();\n\t\taskForPermissions(permissionsForStorage, REQUEST_CODE_STORAGE_PERMISSION);")
p.write_text(s)

# 2. Ikon
icon = Image.open("icon.png").convert("RGBA")
for d, n in dict(mdpi=48, hdpi=72, xhdpi=96, xxhdpi=144, xxxhdpi=192).items():
    out = root / f"res/mipmap-{d}"
    out.mkdir(parents=True, exist_ok=True)
    icon.resize((n, n), Image.LANCZOS).save(out / "mhp_icon.png")

# 3. Nama aplikasi
m = root / "AndroidManifest.xml"
s = m.read_text()
s = replace(s, 'android:label="@string/app_name"', 'android:label="MH Portable 3rd"')
s = s.replace('android:label="@string/app_name"', 'android:label="MH Portable 3rd"')
s, count = re.subn(r'android:(icon|roundIcon)="[^"]*"', r'android:\1="@mipmap/mhp_icon"', s)
assert count, "Atribut ikon tidak ditemukan"
m.write_text(s)

# 4. Nama paket (cari file Gradle di seluruh folder PPSSPP)
pattern = r"""(['"])org\.ppsspp\.ppsspplegacy\1"""
found = []
for g in pathlib.Path("ppsspp").rglob("*.gradle*"):
    if not g.is_file():
        continue
    s, count = re.subn(pattern, '"org.MH.Portable3rd"', g.read_text())
    if count:
        g.write_text(s)
        found.append(str(g))
assert found, "applicationId legacy tidak ditemukan"
print("Nama paket diubah di:", found)
