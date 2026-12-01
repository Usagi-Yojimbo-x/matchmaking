# ---- 1. Start from a small official image that already has Python ----
FROM python:3.12-slim

# ---- 2. Hugging Face runs containers as user 1000, so create that user ----
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH \
    PYTHONUNBUFFERED=1
WORKDIR /home/user/app

# ---- 3. Install libraries first (this layer is cached until requirements.txt changes) ----
COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# ---- 4. Copy the project and build the SQLite database inside the image ----
COPY --chown=user . .
RUN python build_db.py

# ---- 5. Start the web server ----
# Hosts like Render pass the port in the PORT environment variable; locally it falls back to 7860.
# (Shell form, not ["..."] form, so that ${PORT:-7860} gets filled in.)
EXPOSE 7860
CMD uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860}
