FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir --only-binary=:all: cryptography==51.0.1
COPY deploy/wa_webhook_cloud/held_ingress.py /app/held_ingress.py
COPY deploy/wa_webhook_cloud/fastrr_intake.py /app/fastrr_intake.py
EXPOSE 8791
CMD ["python","-B","/app/fastrr_intake.py"]
