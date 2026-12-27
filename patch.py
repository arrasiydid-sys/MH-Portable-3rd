"""Ubah source PPSSPP menjadi mhp3rd. Jalankan: python patch.py <folder ppsspp> <icon.png>"""
import re, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageOps

src, icon = Path(sys.argv[1]), sys.argv[2]
APP_ID, NAME = "org.mhp3rd.portable", "MH Portable 3rd"
android = src / "android"
manifest, gradle = android / "AndroidManifest.xml", android / "build.gradle.kts"
for p in (manifest, gradle, android / "res"):
    assert p.exists(), f"Tidak ditemukan: {p}"

# Ikon adaptif bulat: gambar mengisi area yang terlihat (288 dari 432 px)
img = ImageOps.fit(Image.open(icon).convert("RGBA"), (288, 288), Image.LANCZOS)
mask = Image.new("L", (1152, 1152), 0)
ImageDraw.Draw(mask).ellipse((4, 4, 1148, 1148), fill=255)
img.putalpha(mask.resize((288, 288), Image.LANCZOS))
res = android / "res"
for folder in ("drawable-nodpi", "drawable-anydpi-v26"):
    (res / folder).mkdir(exist_ok=True)
canvas = Image.new("RGBA", (432, 432))
canvas.paste(img, (72, 72))
canvas.save(res / "drawable-nodpi/mhp_icon_fg.png")
img.save(res / "drawable-nodpi/mhp_icon.png")  # untuk Android lama
(res / "drawable-anydpi-v26/mhp_icon.xml").write_text(
    '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">'
    '<background android:drawable="@android:color/black" />'
    '<foreground android:drawable="@drawable/mhp_icon_fg" />'
    '</adaptive-icon>')

# Manifest
m = manifest.read_text()
m = re.sub(r'android:(icon|roundIcon|banner)="[^"]*"', r'android:\1="@drawable/mhp_icon"', m)
m = re.sub(r'android:label="[^"]*"', f'android:label="{NAME}"', m)
m = m.replace('android:authorities="org.ppsspp.ppsspp', 'android:authorities="${applicationId}')
m, n = re.subn(r'<category android:name="android\.intent\.category\.(LEANBACK_)?LAUNCHER"\s*/>', '', m)
assert n, "Kategori LAUNCHER tidak ditemukan"
boot = f'''<activity android:name="org.ppsspp.ppsspp.BootActivity" android:exported="true"
        android:label="{NAME}" android:icon="@drawable/mhp_icon">
        <intent-filter>
            <action android:name="android.intent.action.MAIN" />
            <category android:name="android.intent.category.LAUNCHER" />
        </intent-filter>
    </activity>
    <activity android:name="org.ppsspp.ppsspp.MenuActivity" android:exported="true"
        android:label="Menu {NAME}" android:icon="@drawable/mhp_icon"
        android:taskAffinity="{APP_ID}.menu">
        <intent-filter>
            <action android:name="android.intent.action.MAIN" />
            <category android:name="android.intent.category.LAUNCHER" />
        </intent-filter>
    </activity>
</application>'''
assert "</application>" in m
manifest.write_text(m.replace("</application>", boot))

# Nama paket (tanda tangan memakai debug.keystore bawaan PPSSPP)
gradle.write_text(gradle.read_text() + f"""
android {{
    defaultConfig {{ applicationId = "{APP_ID}" }}
    productFlavors.configureEach {{ applicationId = "{APP_ID}" }}
}}
""")

# Ambil riwayat git lengkap supaya nomor versi bisa dihitung
subprocess.run(["git", "-C", str(src), "fetch", "--unshallow", "--tags"], check=False)

# Activity pembuka
(android / "src/org/ppsspp/ppsspp/BootActivity.java").write_text('''package org.ppsspp.ppsspp;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;

public class BootActivity extends Activity {
    private static final int PICK = 1;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        if (state != null) return;
        if (android.os.Build.VERSION.SDK_INT >= 25) {
            Intent menu = new Intent(this, BootActivity.class).setAction("MENU");
            getSystemService(android.content.pm.ShortcutManager.class).setDynamicShortcuts(
                java.util.Collections.singletonList(
                    new android.content.pm.ShortcutInfo.Builder(this, "menu")
                        .setShortLabel("Menu PPSSPP")
                        .setIntent(menu)
                        .build()));
        }
        if (this instanceof MenuActivity || "MENU".equals(getIntent().getAction())) {
            ask();
            return;
        }
        String iso = getSharedPreferences("BootActivity", MODE_PRIVATE).getString("iso", null);
        if (iso != null && readable(Uri.parse(iso))) {
            play(Uri.parse(iso));
        } else {
            ask();
        }
    }

    private boolean readable(Uri uri) {
        try {
            getContentResolver().openFileDescriptor(uri, "r").close();
            return true;
        } catch (Exception e) {
            return false;
        }
    }

    private void ask() {
        new AlertDialog.Builder(this)
            .setTitle("MH Portable 3rd")
            .setMessage("Pertama kali: buka Menu PPSSPP untuk mengatur folder data (cheat, textures, plugin). Setelah itu buka lagi aplikasi ini dan pilih ISO.")
            .setPositiveButton("Pilih ISO", (d, w) -> {
                Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT);
                i.addCategory(Intent.CATEGORY_OPENABLE);
                i.setType("*/*");
                startActivityForResult(i, PICK);
            })
            .setNegativeButton("Menu PPSSPP", (d, w) -> {
                startActivity(new Intent(this, PpssppActivity.class));
                finish();
            })
            .setOnCancelListener(d -> finish())
            .show();
    }

    @Override
    protected void onActivityResult(int request, int result, Intent data) {
        if (request != PICK || result != RESULT_OK || data == null || data.getData() == null) {
            ask();
            return;
        }
        Uri uri = data.getData();
        getContentResolver().takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION);
        getSharedPreferences("BootActivity", MODE_PRIVATE).edit().putString("iso", uri.toString()).apply();
        play(uri);
    }

    private void play(Uri uri) {
        Intent i = new Intent(this, PpssppActivity.class);
        i.setAction(Intent.ACTION_VIEW);
        i.setData(uri);
        i.putExtra(PpssppActivity.ARGS_EXTRA_KEY, "--pause-menu-exit");
        i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        startActivity(i);
        finish();
    }
}
''')
(android / "src/org/ppsspp/ppsspp/MenuActivity.java").write_text(
    "package org.ppsspp.ppsspp;\n\npublic class MenuActivity extends BootActivity {}\n")
print("Patch selesai")
