# The Big Reveal

A playful Flask page where you can upload a picture and show it as a harmless prank reveal. Uploaded files are checked and converted to WebP before being displayed.

Picture uploads are only available from the password-protected `/admin` page. The admin page is intentionally not linked from the public site.

## Run locally

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:ADMIN_PASSWORD = "choose-a-long-password"
$env:SECRET_KEY = (python -c "import secrets; print(secrets.token_hex(32))")
python app.py
```

Open <http://127.0.0.1:5000>. To upload a picture, go directly to <http://127.0.0.1:5000/admin> and sign in.

## Publish on GitHub and deploy to Render

1. Create a GitHub repository and push these project files to it.
2. In Render, choose **New → Web Service** and connect that repository. The included `render.yaml` generates a secret key and prompts you to set `ADMIN_PASSWORD`.
3. Set a strong, unique `ADMIN_PASSWORD` in the Render environment variables and deploy. Visit your site's `/admin` path to sign in.

Uploads are stored on the service's local filesystem. On Render instances without a persistent disk, uploaded pictures may disappear when the service restarts or redeploys. The latest uploaded picture is visible to all site visitors, so only upload pictures you own or have permission to share.
