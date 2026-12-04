# The client's mock carrier billing API, run from the pack (mounted read-only at /pack).
# Every package is pinned (docker/partner-api.requirements.txt, matching backend/uv.lock).
FROM python:3.12-slim
COPY docker/partner-api.requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --no-deps -r /tmp/requirements.txt
EXPOSE 8088
CMD ["python", "/pack/partner_api/server.py"]
