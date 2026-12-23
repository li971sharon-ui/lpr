# The managed Linux and cluster images use exactly the same application payload.
FROM platewise-offline:2.2.6-local
HEALTHCHECK NONE
CMD ["python","cluster.py","web"]
