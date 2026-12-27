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

# 4. Nama paket
g = root / "build.gradle"
s = g.read_text()
s, count = re.subn(r"""(['"])org\.ppsspp\.ppsspplegacy\1""", "'org.MH.Portable3rd'", s)
assert count, "applicationId legacy tidak ditemukan"
g.write_text(s)
