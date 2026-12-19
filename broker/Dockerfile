FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --only-binary=:all: -r requirements.txt && \
    pip download --only-binary=:all: --no-deps iran-brokers-mcp==0.2.3 -d /tmp && \
    echo "b4d43df6ade0b3565a073032922c1d46a85baecf82e9baeb7d86b5b5a3eed7f0  /tmp/iran_brokers_mcp-0.2.3-py3-none-any.whl" | sha256sum -c - && \
    pip install --no-deps /tmp/iran_brokers_mcp-0.2.3-py3-none-any.whl && pip check
COPY bridge.py .
ENV HOME=/tmp PYTHONDONTWRITEBYTECODE=1
USER 65534:65534
CMD ["python", "-m", "uvicorn", "bridge:app", "--host", "0.0.0.0", "--port", "8090", "--no-access-log"]
