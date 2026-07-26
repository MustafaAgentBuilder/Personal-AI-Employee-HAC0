# vaultio

Shared vault I/O for every MCP package and the orchestrator: repo-root resolution,
env reading (blank = absent), atomic writes, schema-D audit append, and rate-limit
counting. One implementation so `email`/`facebook`/`odoo` and S4 write the vault
identically. See `../README.md`.
