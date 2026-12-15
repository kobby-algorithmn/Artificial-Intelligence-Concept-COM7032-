# JouleTutor - container image (NOT built or tested by the author: provided as a deployment starting point)
FROM python:3.13-slim

# HermiT (the OWL reasoner) is a Java program; Graphviz draws the knowledge map
RUN apt-get update && apt-get install -y --no-install-recommends default-jre-headless graphviz \
    && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home tutor
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# reason once at build time so that containers start from the inference cache
RUN python ontology/reason.py && mkdir -p /data && chown -R tutor /app /data

USER tutor
ENV JOULETUTOR_DATA=/data
VOLUME /data
EXPOSE 8501
HEALTHCHECK CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health')"
CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
