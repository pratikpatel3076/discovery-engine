FROM python:3.11-slim
WORKDIR /app/server
COPY server/requirements.txt .
RUN pip install -r requirements.txt
COPY server/ .
COPY client/ /app/client/
RUN python seed_data.py
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
