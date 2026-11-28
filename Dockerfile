# Servidor FastAPI de Smart Lukas (webhook, OAuth, tareas diarias). La web Streamlit va en Streamlit Community Cloud.
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV BANCO_MODO=simulado LLM_PROVEEDOR=ninguno PORT=8080
EXPOSE 8080
CMD ["sh", "-c", "uvicorn servidor.principal:app --host 0.0.0.0 --port ${PORT}"]
