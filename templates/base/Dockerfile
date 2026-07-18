FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY agent/ agent/
COPY ../../agentos/ /app/agentos/
RUN pip install --no-cache-dir /app/agentos 2>/dev/null || pip install aiokafka pydantic httpx

ENV AGENT_NAME=echo
ENV AGENT_CAPABILITY=echo
ENV KAFKA_BOOTSTRAP=kafka:9092

CMD ["python", "-m", "agent.main"]
