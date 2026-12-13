# How to run ISRIP on your Mac (no programming needed)

This guide assumes you have never done this before. It takes about 30 minutes the first time,
most of it waiting for downloads. You only type four short commands, and each one is given
below exactly as you should type it.

## What ISRIP is, in one paragraph

ISRIP is a website that runs on your own computer (and later on a server). You open it in
Chrome or Safari like any other website. It has a login page, a dashboard, a search box where
you type questions in plain English ("scientists working on monoclonal antibodies in Gujarat"),
lists of researchers, institutes and PhD scholars, and buttons to download results as Excel.
Behind the scenes a "crawler" visits the official websites of the 100 pilot institutes, politely
and only where those websites allow it, and fills the database.

## What you need

- Your Mac, connected to the internet.
- About 10 GB of free disk space.
- Your GitHub login (the ISRIP code is kept in your private GitHub space, `mittal-Biolinx/isrpi`).

## Step 1. Install Docker Desktop (one time)

Docker is a free program that runs ISRIP's parts (database, website, crawler) for you, so you
don't have to install each one separately.

1. Go to **https://www.docker.com/products/docker-desktop/** and click **Download for Mac**.
   Choose **Apple Silicon** if your Mac has an M1/M2/M3/M4 chip (Apple menu → About This Mac
   shows the chip).
2. Open the downloaded file and drag the Docker whale into Applications.
3. Open **Docker** from Applications. Accept the terms. You can skip signing in.
4. Wait until the whale icon in the top menu bar stops animating. Docker is now running.

Note: Docker Desktop is free for small businesses. Larger companies need a paid Docker
subscription; check Docker's current terms if Biolinx has more than 250 employees or more than
US$10 million in annual revenue.

## Step 2. Download ISRIP (one time)

1. Go to **https://github.com/mittal-Biolinx/isrpi** and sign in.
2. Click the green **Code** button, then **Download ZIP**.
3. Open your Downloads folder and double-click the ZIP. You get a folder called `isrpi-main`.
4. Move that folder to your **Documents** folder.

## Step 3. Set your passwords (one time)

1. Open **Terminal** (press Cmd + Space, type `Terminal`, press Enter). A window with text appears.
2. Type this and press Enter (it moves Terminal into the ISRIP folder):

   ```
   cd ~/Documents/isrpi-main
   ```

3. Type this and press Enter (it creates your settings file and opens it in TextEdit):

   ```
   cp .env.example .env && open -e .env
   ```

4. In TextEdit, change these lines and save (Cmd + S):
   - `ISRIP_ADMIN_EMAIL=` your login email for ISRIP (any email you like).
   - `ISRIP_ADMIN_PASSWORD=` a password of at least 10 characters. This is how you will log in.
   - `ISRIP_SECRET_KEY=` type a long random jumble of letters and numbers (30 or more).
   - `POSTGRES_PASSWORD=` another random jumble of letters and numbers.

   **Use only letters and numbers** in these values (no spaces, and no symbols such as
   `# @ / : % $`). In this file a `#` starts a note and `$` has a special meaning, so symbols can
   silently change your password. Make passwords strong by making them long instead.
   - `ISRIP_USER_AGENT=` replace `https://example.org/isrip-bot` with a page on biolinx.net (or
     your company website) that explains the research directory. Websites see this name when
     ISRIP visits them, so they know who is crawling and how to reach you.
   - `ANTHROPIC_API_KEY=` leave empty for now (see "AI extraction" below).

   Close TextEdit.

## Step 4. Start ISRIP

In the same Terminal window type this and press Enter:

```
docker compose up -d --build
```

The first time this takes 5 to 15 minutes (it downloads and prepares everything). Later starts
take a few seconds. When it finishes you see lines ending in `Started`.

## Step 5. Open it

Open Chrome or Safari and go to **http://localhost:3000**

Log in with the email and password you set in Step 3.

What you will see on first login: the dashboard shows **100 institutions** and **0 researchers**.
That is correct. ISRIP never shows invented numbers: every figure is counted from the real
database, and the database is empty until the crawler has visited the institute websites.

## Step 6. Run your first crawl

1. In the left menu click **Crawler management**.
2. Under "Registered websites" you see the 100 pilot institutes. Some are marked in red with a
   note such as "bot protection page" or "robots.txt could not be read". Those are paused on
   purpose: ISRIP never gets around a website's protection.
3. Pick an institute and click **Run**. Start with 3 to 5 institutes, not all 100.
4. The crawler waits at least 5 seconds between pages on each website and reads up to 500 pages
   per institute (it needs each person's own profile page to find their e-mail and phone), so one
   institute can take up to about 45 minutes. Leave your Mac awake. The "Recent runs" table refreshes by itself.
5. Click a run number (for example `#1`) to see its report: pages read, pages blocked and why,
   new researchers found, and anything sent for human review.
6. Then go to **Researcher directory** and try a search.

After an institute's first run, it is re-checked automatically on its schedule (monthly by
default; you can change this on the same screen). Nothing is crawled until you start it once.

## Everyday use

- **Stop ISRIP**: in Terminal, `cd ~/Documents/isrpi-main` then `docker compose stop`.
- **Start again**: `cd ~/Documents/isrpi-main` then `docker compose up -d`.
- Your data is kept between restarts. It is only deleted if you run `docker compose down -v`
  (the `-v` means "delete data"), so don't type that unless you want to start over.
- Your Mac must be on and Docker running for ISRIP to work, and only you can open it
  (http://localhost:3000 means "this computer"). To let your team use it, it needs a server; see
  "Moving to a server" below.

## Getting an update (your data is kept)

1. Wait until no crawl shows *running* or *queued*.
2. In Terminal: `cd ~/Documents/isrpi-main` then `docker compose down` (without `-v`, so your data stays).
3. In Finder, rename the folder `isrpi-main` in Documents to `isrpi-old`.
4. Download the ZIP again from GitHub (Code → Download ZIP), unzip it, and move the new `isrpi-main` folder into Documents.
5. In Terminal: `cp ~/Documents/isrpi-old/.env ~/Documents/isrpi-main/.env` (copies your passwords across).
6. Then: `cd ~/Documents/isrpi-main` and `docker compose up -d --build`.

When everything works you can delete `isrpi-old`.

## Adding people

Go to **Administration**, fill in email, name, role and a password, and click **Add user**.
Roles: **Admin** (everything), **Curator** (check and correct data, run crawls), **Viewer**
(search and export), **Sales** (viewer plus the Biolinx commercial screens).

## AI extraction (optional, paid)

Without an API key ISRIP reads institute pages with built-in rules. That works well on tidy
faculty-directory pages and less well on messy ones. With a key, ISRIP also asks Claude (an AI
model) to read each relevant page. Safeguards: the AI result is only kept if the person's name
and email literally appear on the page, so the AI cannot invent people.

To turn it on: sign in at https://console.anthropic.com, create an API key, paste it after
`ANTHROPIC_API_KEY=` in your `.env` file, then run `docker compose up -d` again. Costs are
charged by Anthropic per page read; see the cost section of the blueprint. You can switch
`ISRIP_LLM_MODEL` to `claude-haiku-5-5` for a much cheaper (less accurate) model.

## If something goes wrong

- **"Cannot connect to the Docker daemon"**: Docker Desktop is not open. Open it, wait for the
  whale to settle, try again.
- **"container isrpi-main-api-1 is unhealthy" or "dependency failed to start"**: see what went
  wrong with `docker compose logs api --tail 30`. The last lines say why in plain words. The usual
  cause is a symbol in a password in `.env`. Fix it (letters and numbers only), then run
  `docker compose down -v` and `docker compose up -d --build`. The `down -v` is needed because the
  database remembers the password from its very first start.
- **"port is already allocated" / "address already in use"**: something else uses port 3000.
  Quit other development programs, or restart the Mac, then try again.
- **The page says "Login failed"**: check the email and password in your `.env` file. They are
  only used the very first time ISRIP starts. If you changed them later, run
  `docker compose down -v` (this deletes data) and `docker compose up -d --build` to start fresh.
- **A crawl shows "blocked"**: the website did not allow automated reading, or could not be
  reached. This is expected for some institutes; it is not an error to fix.
- To see what the crawler is doing: `docker compose logs worker --tail 50`.

## Moving to a server (when your team needs it)

The same four steps work on a rented Linux server. Recommended for the pilot: an AWS Lightsail
instance with 8 GB memory in the Mumbai region (about US$44 a month; see the cost estimate in the
blueprint). You also need a web address (for example research.biolinx.net) and an HTTPS
certificate. This part needs someone comfortable with servers for about half a day; the
blueprint's deployment section lists the exact steps for them.

## Adding more institutions from the Excel list

The `data/institution_batches` folder holds 38 Excel files of 100 institutes each. Batch 1 has the most research-active national labs.

**Step A: let the app find the department pages (recommended)**
1. In the app, go to **Crawler**, then **Find department pages**, and choose a batch file. You can choose several.
2. The app visits each institute's website. It follows robots.txt and waits 5 seconds between pages, so it takes about 2 to 4 minutes per institute, or 3 to 6 hours for a batch of 100. You can leave it running and close the browser. Crawls you start meanwhile wait until it finishes.
3. When it says "done", press **Download**. You get the same file with a row under each institute for every department found (green cells). The notes column says when nothing could be found.
4. Check the green rows, delete wrong ones, and add any that are missing.

**Step B: fill in by hand (for anything the app missed)**
- Paste the link of the page that lists the institute's scientists or faculty into the yellow column M.
- **Several departments?** Insert a row under the institute for each department (right-click the row number, then Insert). In that row fill only column M (the link) and column N (the department name). Or put several links in one cell, each on its own line (Alt+Enter on Windows, Option+Enter on Mac). You can write the department first, like `Chemistry: https://...`.

**Step C: import**
1. Go to **Crawler**, then **Import institution list**, and choose the file. The app shows how many pages it added and lists any links it could not use.
2. The institutes appear under **Registered websites**. Press **Run** on each one. Nothing runs by itself.
3. Researchers found on a department's page are saved with that department's name. An institute with many departments automatically gets a bigger page allowance (about 80 pages per department, up to 3,000).

You can upload the same file again after adding more links. Links already in the app are not added twice.
