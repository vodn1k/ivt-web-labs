# © 2026 Каменский Ярослав Владиславович
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8080 IMAGE_STORAGE=/app/data/images
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt     && useradd --uid 10001 --create-home appuser     && mkdir -p /app/data/images     && chown -R appuser:appuser /app
COPY --chown=appuser:appuser app.py gunicorn.conf.py .
COPY --chown=appuser:appuser templates ./templates
COPY --chown=appuser:appuser static ./static
USER appuser
EXPOSE 8080
CMD ["gunicorn", "--config", "gunicorn.conf.py", "app:app"]
