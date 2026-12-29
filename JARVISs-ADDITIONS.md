# JARVISs additions

This repository keeps the OpenJarvis source tree intact and adds a small
JARVISs layer on top.

## Fast answers and skills

`openjarvis.smart_router.route_request()` selects a fast path for short,
single-turn messages. Longer, structured, multi-part, code, and planning
requests are sent to the existing skill/agent layer. The router uses request
structure instead of a fixed list of deep-research keywords, so a long
question is still handled correctly even when its wording is unexpected.

## Norwegian voice

Use `configs/openjarvis/examples/jarviss-norwegian-fast.toml` as the starting
configuration. It selects Norwegian speech recognition (`no`), a small model
for low latency, and a slightly faster speech rate. The exact spoken voice is
provided by the selected TTS backend.

## Windows executable

Run `deploy/windows/build-jarviss.ps1` from the repository root after Python
and the project dependencies are installed. The generated application is
placed under `dist/JARVISs`.

## Accounts

The API now exposes local account endpoints under `/v1/account` for register,
login, current-user lookup, and logout. Passwords are scrypt-hashed and
sessions are stored in the local SQLite runtime directory. A production
internet deployment should still use HTTPS and a dedicated identity provider.
