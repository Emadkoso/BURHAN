FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 BURHAN_POLICY_GATE_HOST=0.0.0.0
ENV PYTHONPATH=/app/burhan_policy_gate:/app
WORKDIR /app
COPY burhan_policy_gate /app/burhan_policy_gate
COPY burhan_warrant /app/burhan_warrant
COPY ebi_v01 /app/ebi_v01
COPY gate_v01 /app/gate_v01
COPY udt_v01 /app/udt_v01
EXPOSE 8080
CMD ["python", "-m", "policy_gate.server"]
