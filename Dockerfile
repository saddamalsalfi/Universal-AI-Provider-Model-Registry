FROM python:3.14-slim
WORKDIR /app
COPY dist/uaireg-0.4.1-py3-none-any.whl /app/
RUN python -m pip install --no-cache-dir '/app/uaireg-0.4.1-py3-none-any.whl[server]' && useradd --create-home --uid 12001 registry
USER registry
ENV UAIREG_HOME=/home/registry/data
ENTRYPOINT ["python","-m","uaireg"]
CMD ["demo","--format","json"]
