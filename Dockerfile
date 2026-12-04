FROM python:3.12-slim@sha256:a6e34c598f2467ed0e9a8d349809fcd8b5c603269512df273a0bb1784edc11b1
WORKDIR /app
COPY src src
COPY tests tests
COPY fixtures fixtures
CMD ["sh","-ec","python -m unittest discover -s tests && python -m src.app evaluate"]
