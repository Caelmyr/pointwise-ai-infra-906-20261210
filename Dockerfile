FROM python:3.11-slim
WORKDIR /tour
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/tour/src
COPY src /tour/src
RUN mkdir /show-data && chown 10001:10001 /show-data
USER 10001:10001
EXPOSE 8080
CMD ["python", "-m", "rollcall", "--db", "/show-data/show-book.json", "serve", "--bind", "0.0.0.0", "--port", "8080"]
