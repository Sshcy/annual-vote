FROM python:3.12-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py roster.py cloud.py ./
USER 10001
EXPOSE 8080
CMD ["gunicorn","--workers","1","--threads","8","--bind","0.0.0.0:8080","cloud:app"]
