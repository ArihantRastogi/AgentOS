FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml .
COPY agentos/ agentos/
RUN pip install --no-cache-dir .

COPY templates/examples/reverse/handlers.py ./handlers.py

ENV AGENT_NAME=reverse
ENV AGENT_CAPABILITY=reverse
ENV HANDLERS_MODULE=handlers
ENV KAFKA_BOOTSTRAP=agentos-redpanda:9092

CMD ["python", "-m", "agentos.agent_runtime.runner"]
