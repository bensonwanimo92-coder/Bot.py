# Persistent Android release signing

The release workflow requires a persistent signing key. A temporary key would make later updates incompatible with the installed app.

1. Download the private keystore bundle prepared for this project and keep it private.
2. In GitHub open **Settings → Secrets and variables → Actions → New repository secret**.
3. Add the four secrets listed in the bundle's `GITHUB_SECRETS.txt` file.
4. Keep a secure offline backup of the original keystore and password details. Do not commit them to Git.

The first APK signed with this key will not update the earlier debug-signed installation in place; uninstall the debug build once, then install the release APK. Every later release signed with the same key can update normally.
