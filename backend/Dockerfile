FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1
# The CPU build of PyTorch is several GB smaller than the default one.
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd --create-home resolveiq && mkdir -p storage /home/resolveiq/.cache && chown -R resolveiq storage /home/resolveiq
USER resolveiq
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && python -m app.seed && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
