1. Edit config.json: replace both "change-me" passwords (they are refused until you do).
2. Run: python server.py   (Python 3.8+, first run: pip install -r requirements.txt)
3. Open http://localhost:8000  (upload page: /upload)
To let others reach it, put it on a host with a persistent disk and HTTPS.

upload_password is YOUR owner password. Approve other uploaders on /upload. Only you can delete or approve uploaders.

Set "site_url" in config.json to your public address (https://...). It is printed and linked on every downloaded page.

full_page_link: true makes the whole page clickable; false links only the footer (the cover stays fully clickable).
