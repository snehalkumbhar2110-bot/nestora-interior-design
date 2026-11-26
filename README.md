# NESTORA – Design Your Dream Space

Interior-design website built with **Django + SQLite + HTML/CSS/JavaScript**.
Everything runs on your own computer. **No paid API, no subscription, no API key.**

This is your original Nestora project, upgraded. Your home page, design, accounts,
wishlist, reviews, consultation, newsletter and contact features are all still there.

---

## 1. Run it on Windows (VS Code)

1. Extract the ZIP and open the **Nestora** folder in VS Code (File → Open Folder).
2. Open the terminal in VS Code (Terminal → New Terminal). Use **PowerShell**.
3. Run these commands one by one:

```powershell
python -m venv venv
venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

4. Open <http://127.0.0.1:8000/> in your browser.

If PowerShell says scripts are disabled, run this once and try again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

(or use Command Prompt and run `venv\Scripts\activate.bat` instead).

**Important:** `python manage.py migrate` is required. This upgrade adds new database tables
(`RoomPhoto`, `SavedDesign`) and two new consultation fields. Your existing data
(users, reviews, wishlist, consultations) is kept.

Optional extras:

```powershell
python manage.py createsuperuser     # to open the admin at /admin/
python manage.py test                # runs the automated tests
```

---

## 2. What's new

| Feature | Where | Needs login? |
|---|---|---|
| **Design Studio** – Take Photo / Upload from Gallery, preview, retake, remove, generate | `/studio/` | Yes |
| Design result: original vs design slider, **Download**, **Try Another Design** | `/design/<id>/` | Yes (owner only) |
| **My Gallery** – photos and saved designs, favourites, delete | `/gallery/` | Yes |
| **Dashboard** – profile, photos, designs, wishlist, favourites, consultations | `/dashboard/` | Yes |
| **Budget Planner** with chart | `/budget-planner/` | No |
| **Colour Palette Generator** with HEX codes | `/colour-palette/` | No |
| **Product Recommendations** (room + style + budget) | `/recommendations/` | No |
| **Design Comparison** – original vs design, plus all 7 styles | `/design/<id>/compare/` | Yes |
| **Improved chatbot** – rooms, styles, budgets ("50k", "1 lakh"), colours, small rooms | chat button on home page | No |
| Consultation form now has a **Preferred Time** | home page | No |

Also fixed while upgrading: sign-up now enforces Django's password rules, forms validate their
input, the chatbot endpoint is CSRF-protected, wishlist links can only be http/https, debug
`print` calls were removed, and the invalid `MAILERS` setting became `EMAIL_BACKEND`.

---

## 3. About "AI room transformation" – please read

**By default Nestora does NOT use AI to redesign your room.** Being honest about this matters:

* **Default mode – "Colour & mood preview" (works everywhere, free, instant).**
  It takes *your own photo*, finds plain wall areas, recolours them in the chosen
  style/colour and adjusts the lighting mood. It **does not add or change furniture.**
  It is labelled "Colour & mood preview" on every page and is never called AI.
  It works best on plain, evenly lit walls and can miss walls or tint windows in busy photos.
* **Optional – real local AI (Stable Diffusion image-to-image).** Free and open source, but
  you must set it up yourself, and it needs a multi-GB one-time model download and a lot of
  RAM. It is slow on a normal laptop CPU (minutes per image) and quick only on an NVIDIA GPU.
  It keeps the rough layout of your photo but cannot guarantee furniture placement or
  architecture. **This code path was written but could not be run in the environment where
  this project was prepared, so it is untested.** If it fails, Nestora falls back to the
  colour & mood preview and tells you.

To try it:

```powershell
pip install -r requirements-ai.txt
copy .env.example .env
# edit .env and set:  NESTORA_AI_BACKEND=diffusers
python manage.py runserver
```

A "Use local AI" tick box then appears in the Design Studio. The model name is in `.env`
(`NESTORA_AI_MODEL`); check that the model you choose is free to use under its licence.
No stock photo is ever shown as your transformed room.

---

## 4. Camera and gallery upload

* **Take Photo** opens the phone camera on Android/iPhone browsers that support the HTML `capture` attribute.
  On a laptop or any browser without support it opens the normal file picker (this is the fallback).
* **Upload from Gallery** always opens the normal picker.
* Both show a preview with **Use this photo / Retake or Change / Remove**.
* Checked in the browser *and again on the server*: JPG, PNG or WEBP only, max 5 MB, at least 300 px,
  must be a real image. The saved copy is re-encoded, which removes hidden location (GPS) data.
* The old box on the home page still only previews a photo in your browser; its new buttons point
  to the Design Studio where photos are actually saved.

To test on your phone over Wi-Fi (same network as the laptop):

```powershell
$env:DJANGO_ALLOWED_HOSTS="*"
python manage.py runserver 0.0.0.0:8000
```

then open `http://<your-laptop-IP>:8000/` on the phone. Stop the server and close the terminal afterwards.

## 5. Privacy

Room photos and designs are **not** served from a public `/media/` URL. They are streamed by
`core/features.py → private_media` only to the logged-in owner. Another user (or a logged-out visitor)
cannot open them; other people's design pages return "404 Not Found".

## 6. Project layout

```
Nestora/
├── manage.py  requirements.txt  requirements-ai.txt  README.md  .env.example  .gitignore
├── config/            settings.py (reads .env), urls.py
├── core/
│   ├── models.py      Contact, Review, Consultation, Newsletter, Wishlist, RoomPhoto, SavedDesign
│   ├── views.py       original views (chat, forms, auth, wishlist)
│   ├── features.py    NEW views: studio, gallery, dashboard, planners, private media
│   ├── design_engine.py  NEW palettes, budgets, recommendations, photo preview, optional AI
│   ├── chatbot.py     NEW local rule-based chatbot
│   ├── migrations/    0001-0005 (yours) + 0006 (new)
│   └── tests.py       automated tests
├── templates/         index.html, wishlist.html (yours) + studio/ (new pages)
├── static/            css/studio.css, js/studio.js, compare.js, swatches.js, studio-common.js
└── media/             created photos (private, git-ignored)
```

## 7. Product links and prices

Product ideas link to **search pages** on Amazon India and IKEA India, so the links always work.
Prices shown are **rough estimates, not live prices**, and Nestora does not claim stock or availability.
Product pictures are emoji icons because no copyright-free product photos are bundled.
The home page's existing photos are loaded from Unsplash links that were already in your project
(they need internet).

## 8. GitHub

```powershell
git init                 # skip if the folder already has a .git folder
git add .
git commit -m "Nestora upgrade"
```

Create an empty repository on github.com, then:

```powershell
git remote add origin https://github.com/<your-username>/<repo-name>.git
git branch -M main
git push -u origin main
```

`.gitignore` keeps `venv/`, `.env`, `db.sqlite3` and `media/` out of GitHub. If an earlier commit or
staging already included cache files or the database, run
`git rm -r --cached --ignore-unmatched "**/__pycache__" db.sqlite3` once before committing.

## 9. Free hosting – realistic options

Hosting limits change, so **check the provider's current page before relying on this**.

* **PythonAnywhere (free "Beginner" account)** – suits Django + SQLite. At the time of writing: one web app at
  `yourname.pythonanywhere.com`, 512 MB disk, 100 CPU-seconds/day for consoles, outbound internet restricted
  to an allow-list, and the free web app must be renewed periodically (about monthly). Steps: upload the code
  from GitHub, create a virtualenv, `pip install -r requirements.txt`, `python manage.py migrate`,
  `python manage.py collectstatic`, set `DJANGO_ALLOWED_HOSTS`, `DJANGO_DEBUG=False`, a long
  `DJANGO_SECRET_KEY`, and `DJANGO_CSRF_TRUSTED_ORIGINS` in the Web tab, and map `/static/` to the
  `staticfiles` folder. The 512 MB disk also limits how many photos can be stored. The wishlist's
  "fetch product from link" feature may not work because of the outbound allow-list.
* **Render / similar free tiers** – free web services typically sleep when idle and use temporary disks, so
  SQLite data and uploaded photos can disappear on restart. Fine for a demo, not for real user data.
* The **optional AI mode is not realistic on any free host** (too little RAM/CPU). Use it locally.

Before going online, `settings.py` still needs production steps (`collectstatic`, a real `SECRET_KEY`,
`DEBUG=False`, HTTPS). Use Django's `python manage.py check --deploy` as a checklist.

## 10. Licences

Django (BSD), Pillow (HPND), NumPy (BSD), Requests (Apache-2.0), Beautiful Soup (MIT).
No paid packages. The optional AI packages and model have their own licences.
