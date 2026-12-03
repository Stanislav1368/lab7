FROM python:3.11-slim

WORKDIR /app

# Сначала зависимости — слой кэшируется, пока не менялся requirements.txt
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
