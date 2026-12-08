# writes the WebApp Manager presets into the overlay. Run from this folder's parent.
from pathlib import Path
O = Path("overlay/etc/skel/.local/share/applications"); O.mkdir(parents=True, exist_ok=True)
for name, code, url, icon in (
    ("Discord", "Discord1001", "https://discord.com/app", "discord"),
    ("Telegram", "Telegram1002", "https://web.telegram.org/", "telegram"),
    ("Claude", "Claude1003", "https://claude.ai/", "claude"),
    ("GitHub", "GitHub1004", "https://github.com/", "github"),
    ("Gmail", "Gmail1005", "https://mail.google.com/", "gmail"),
    ("Google Drive", "GoogleDrive1006", "https://drive.google.com/", "google-drive"),
):
    i = f"lesbin-webapp-{icon}"
    (O / f"WebApp-{code}.desktop").write_text(f"""[Desktop Entry]
Version=1.0
Name={name}
Comment=Web App
Exec=lesbin-webapp {code} {i} {url}
Terminal=false
X-MultipleArgs=false
Type=Application
Icon={i}
Categories=GTK;WebApps;
MimeType=text/html;text/xml;application/xhtml_xml;
StartupWMClass=WebApp-{code}
StartupNotify=true
X-WebApp-Browser=Waterfox
X-WebApp-URL={url}
X-WebApp-CustomParameters=
X-WebApp-Navbar=false
X-WebApp-PrivateWindow=false
X-WebApp-Isolated=true
""")
