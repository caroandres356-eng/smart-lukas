# API, bot de Telegram en polling y tareas diarias. La web Streamlit va en Streamlit Community Cloud.
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV BANCO_MODO=simulado LLM_PROVEEDOR=ninguno TELEGRAM_MODO=polling PORT=8080
EXPOSE 8080
CMD ["python", "scripts/arrancar.py"]
