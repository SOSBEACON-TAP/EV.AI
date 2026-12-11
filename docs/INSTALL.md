# Installing EV AI

## 1. The Windows app
1. Download the newest `EV_AI-Windows` zip from the repo's **Actions** tab (latest build) or **Releases** page.
2. Right-click the zip, **Extract All...**, and put the folder somewhere permanent such as `C:\EV_AI`. Do not run it from inside the zip.
3. If Windows says a DLL is missing, install the "Microsoft Visual C++ Redistributable 2015-2022 (x64)" from Microsoft once.
4. Open the extracted folder and run **EV_AI.exe**. On first start, open the gear (Settings) and add your AI provider and key.
5. Updating later: use the in-app update. Your settings are also copied to `%APPDATA%\EV_AI\carry` and restored if you ever extract a new build into a new folder.

## 2. The Chrome extension
1. In EV AI open **Settings** and find the Chrome extension section (INSTALL / PAIR). EV shows where the extension folder is.
2. In Chrome go to `chrome://extensions`, turn on **Developer mode** (top right), click **Load unpacked** and choose the `chrome_extension` folder inside the EV AI folder.
3. Click the puzzle icon, pin **EV AI**, open it and press **Pair** (EV AI must be running).
4. After an EV update, open `chrome://extensions` and press the reload icon on EV AI if the version number did not change by itself.

## 3. Sign in with Google (optional)
Settings, Accounts, **SIGN IN WITH GOOGLE**, choose your account and press Allow. Until Google finishes verifying the app you will see "Google hasn't verified this app": click **Advanced**, then **Go to EV AI (unsafe)**. If there is no Advanced link, the account has to be added under Audience, Test users in Google Cloud.

## 4. Android
Install the latest `EV-AI-Android` APK from that repo's Releases or Actions page and allow "install unknown apps" when asked.
