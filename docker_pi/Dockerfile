FROM python:3.13-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

RUN useradd --create-home fracker && chown fracker:fracker /app
USER fracker

COPY --chown=fracker:fracker . .
RUN chmod +x docker_pi/entrypoint.sh

ENV FLASK_APP=run.py PYTHONUNBUFFERED=1

EXPOSE 5000

ENTRYPOINT ["./docker_pi/entrypoint.sh"]
