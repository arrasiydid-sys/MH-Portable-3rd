import re, pathlib
from PIL import Image

root = pathlib.Path("ppsspp/android")

def replace(text, old, new):
    assert old in text, "Kode PPSSPP berubah, tidak ketemu: " + old
    return text.replace(old, new, 1)

# 1. Pilih ISO sekali, lalu selalu langsung ke game
src = root / "src/org/ppsspp/ppsspp"
(src / "MhLauncher.java").write_text("""package org.ppsspp.ppsspp;

import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.os.Environment;
import android.provider.DocumentsContract;
import java.io.File;
import java.io.FileOutputStream;
import android.net.Uri;
import android.os.Bundle;
import android.widget.Toast;

public class MhLauncher extends Activity {
	@Override
	protected void onCreate(Bundle state) {
		super.onCreate(state);
		if (state != null) return;
		if (checkSelfPermission(PERM) == PackageManager.PERMISSION_GRANTED) next();
		else requestPermissions(new String[] {PERM}, 3);
	}

	private static final String PERM = android.Manifest.permission.WRITE_EXTERNAL_STORAGE;

	@Override
	public void onRequestPermissionsResult(int code, String[] perms, int[] results) {
		if (results.length > 0 && results[0] == PackageManager.PERMISSION_GRANTED) next();
		else finish();
	}

	private void next() {
		String psp = getPreferences(MODE_PRIVATE).getString("psp", null);
		String iso = getPreferences(MODE_PRIVATE).getString("iso", null);
		if (psp == null || !new File(psp).isDirectory()) {
			Toast.makeText(this, "1. Pilih folder PSP", Toast.LENGTH_LONG).show();
			startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE), 2);
		} else if (iso == null || !readable(Uri.parse(iso))) {
			pick();
		} else {
			try {
				FileOutputStream out = new FileOutputStream(new File(getFilesDir(), "memstick_dir.txt"));
				out.write(psp.getBytes("UTF-8"));
				out.close();
				start(iso);
			} catch (Exception e) {
				Toast.makeText(this, "Gagal menyimpan folder PSP", Toast.LENGTH_LONG).show();
				finish();
			}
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

	private void pick() {
		Toast.makeText(this, "2. Pilih file ISO Monster Hunter Portable 3rd", Toast.LENGTH_LONG).show();
		Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT);
		i.addCategory(Intent.CATEGORY_OPENABLE);
		i.setType("*/*");
		startActivityForResult(i, 1);
	}

	@Override
	protected void onActivityResult(int request, int result, Intent data) {
		if (result != RESULT_OK || data == null || data.getData() == null) {
			finish();
			return;
		}
		Uri uri = data.getData();
		if (request == 2) {
			// "primary:Folder/PSP" menjadi path biasa
			String[] id = DocumentsContract.getTreeDocumentId(uri).split(":", 2);
			String base = id[0].equals("primary")
				? Environment.getExternalStorageDirectory().getAbsolutePath() : "/storage/" + id[0];
			String path = id.length > 1 && !id[1].isEmpty() ? base + "/" + id[1] : base;
			if (!new File(path).isDirectory()) {
				Toast.makeText(this, "Pilih folder di penyimpanan internal", Toast.LENGTH_LONG).show();
				finish();
				return;
			}
			getPreferences(MODE_PRIVATE).edit().putString("psp", path).apply();
			next();
			return;
		}
		getContentResolver().takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION);
		getPreferences(MODE_PRIVATE).edit().putString("iso", uri.toString()).apply();
		next();
	}

	private void start(String iso) {
		Intent i = new Intent(this, PpssppActivity.class);
		i.putExtra(PpssppActivity.ARGS_EXTRA_KEY, "--pause-menu-exit \\"" + iso + "\\"");
		i.putExtra("mhp.iso", iso);
		startActivity(i);
		finish();
	}
}
""")

p = src / "PpssppActivity.java"
s = p.read_text()
# Jaga izin akses ISO agar tidak dilepas PPSSPP
s = replace(s, "ContentUri.queueShortcutUri(this, getIntent().getStringExtra(SHORTCUT_EXTRA_KEY));",
    'ContentUri.queueShortcutUri(this, getIntent().getStringExtra("mhp.iso"));')
# Matikan proses saat keluar, supaya buka berikutnya langsung boot lagi
s, count = re.subn(r"@Override\s+(public|protected) void onDestroy\(\)",
    r"@Override\n\t\1 void onDestroy() {\n\t\tonDestroyAsli();\n\t\tif (isFinishing()) System.exit(0);\n\t}\n\n\tprivate void onDestroyAsli()", s, count=1)
assert count, "onDestroy tidak ditemukan"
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
s, count = re.subn(r"<intent-filter(?:(?!</intent-filter>).)*?android\.intent\.action\.MAIN.*?</intent-filter>", "", s, flags=re.S)
assert count, "Menu peluncur tidak ditemukan"
s = replace(s, "</application>", """<activity android:name="org.ppsspp.ppsspp.MhLauncher" android:exported="true"
            android:theme="@android:style/Theme.Black.NoTitleBar">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>
    </application>""")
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
