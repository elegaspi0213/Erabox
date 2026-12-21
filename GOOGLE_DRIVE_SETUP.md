# Connecting Erabox to Google Drive

> **Using the official installer from [erabox.app](https://www.erabox.app)?** You don't need this page.
> Click **Google Drive** in Erabox and sign in. This page is only for people who build Erabox themselves.

Google requires every app that uploads to Drive to have its own **OAuth client** (a "sign-in key").
A build from source doesn't include Erabox's key, so you make your own once. It's free and takes about 5 minutes.

## 1. Create the key (Google Cloud Console)
1. Go to **console.cloud.google.com/projectcreate** and create a project named `Erabox`.
2. Open **APIs & Services → Library**, search **Google Drive API**, and click **Enable**.
3. Open **Google Auth Platform** (formerly *OAuth consent screen*):
   - App name: `Erabox`. Support email: your email.
   - Audience: **External**.
   - Contact email: your email. Finish.
   - Open **Audience** → **Test users** → **+ Add users** → enter **your Gmail address** → **Save**.
     *Skipping this gives "Error 403: access_denied … app is being tested".*
   - Add the Gmail of anyone else who will use your Erabox the same way (up to 100).
4. Open **Clients → Create client**:
   - Application type: **Desktop app**. Name: `Erabox`.
   - Click **Create**, then **Download JSON**.

## 2. Load it in Erabox
1. In Erabox, click **Google Drive** in the sidebar.
2. Click **Choose the JSON file…** and pick the file you downloaded (`client_secret_….json`).
3. Click **Connect Google Drive**. Your browser opens. Sign in and allow access.
   - Google says *"Google hasn't verified this app"* because the key is your own.
     Click **Advanced → Go to Erabox (unsafe)**. This only grants access to *your* Drive,
     for files *Erabox itself creates*.
4. Back in Erabox, click **Back up everything**, or select photos and click **Upload to Drive**.

## The 7-day sign-out (Testing mode)
While your Google app is in **Testing**, Google signs Erabox out every 7 days. Erabox shows a message.
Click **Connect Google Drive** again and queued uploads continue.

To stop that, publish the app: **Audience → Publish app**. Google first requires a **homepage URL**,
a **privacy policy URL** and the site's **authorized domain** on the **Branding** page. Leave the logo
empty, since a logo triggers Google's review.

## What Erabox can and can't do in your Drive
- It uses the `drive.file` permission, so it can **only see files it uploaded**, not the rest of your Drive.
- Files go to `My Drive › Erabox › 2026 › 2026-12` (by the date the photo was taken).
- Moving a photo to the Recycle Bin on your PC **does not** delete it from Drive.
- To revoke access at any time: **myaccount.google.com/permissions** → Erabox → *Remove access*,
  or click **Disconnect** in Erabox.

## Sharing Erabox with friends
Your key works for anyone. Friends can install Erabox with your key built in, and they'll see the same
*"unverified app"* screen. Google limits unverified apps to 100 different users. Beyond that you'd submit
the app for Google's verification (free for the `drive.file` permission, but it needs a website and a privacy policy).
