FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml .
COPY agentos/ agentos/
RUN pip install --no-cache-dir .

COPY templates/examples/echo/handlers.py ./handlers.py

ENV AGENT_NAME=echo
ENV AGENT_CAPABILITY=echo
ENV HANDLERS_MODULE=handlers
ENV KAFKA_BOOTSTRAP=redpanda:9092

CMD ["python", "-m", "agentos.agent_runtime.runner"]
