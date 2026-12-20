FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOST=0.0.0.0 PORT=8080 DATA_DIR=/data OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
WORKDIR /srv
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 ca-certificates && useradd -u 10001 -m runner && mkdir /data && chown runner /data
COPY requirements-service.txt fetch_assets.py ./
RUN pip install --no-cache-dir -r requirements-service.txt && python fetch_assets.py
COPY . .
USER runner
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=6s --start-period=50s CMD python -c "import os,urllib.request;urllib.request.urlopen('http://127.0.0.1:'+os.environ['PORT']+'/healthz',timeout=4)"
CMD ["python","server.py"]
