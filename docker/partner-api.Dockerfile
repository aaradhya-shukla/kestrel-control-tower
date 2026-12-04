# The client's mock carrier billing API, run from the pack (mounted read-only at /pack).
FROM python:3.12-slim
RUN pip install --no-cache-dir fastapi==0.165.1 uvicorn==0.55.0
EXPOSE 8088
CMD ["python", "/pack/partner_api/server.py"]
