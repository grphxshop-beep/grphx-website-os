FROM python:3.12-slim
WORKDIR /app
COPY . /app
ENV PYTHONUNBUFFERED=1
ENV PORT=8791
EXPOSE 8791
CMD ["sh", "-c", "python3 .agents/skills/grphx-whatsapp-concierge-agent/scripts/wa_concierge_server.py --port ${PORT:-8791} --live-reply"]
