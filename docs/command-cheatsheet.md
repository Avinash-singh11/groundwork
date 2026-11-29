# Command cheatsheet

Commands the owner has run and understood, grouped by tool. Added by `/wrap` after each session.
Format: command | what it does | when to use it. Windows PowerShell unless the tool says otherwise.

## Git (run manually, on `main`)
| Command | What it does | When to use it |
| --- | --- | --- |
| `git status` | Shows changed, staged and untracked files | Before every `git add` (check `.env` is not listed) |
| `git diff` | Shows line-by-line changes not yet staged | Before committing, to review your own work |
| `git add <file1> <file2>` | Stages only the named files (never `git add .`) | After reviewing each file with `git diff <file>` |
| `git add -p` | Stages a file chunk by chunk, so you pick which edits go in | When a file has two unrelated changes |
| `git diff --staged` | Shows exactly what the next commit will contain | Right before `git commit` |
| `git restore --staged <file>` | Un-stages a file you added by mistake | When `git status` shows a wrong file staged |
| `git commit -m "message"` | Saves a snapshot with a message | After staging |
| `git push origin main` | Uploads your commits to GitHub's `main` | End of the session |
| `git push -u origin main` | Same, and remembers the remote so later `git push` works | First push only |
| `git pull --rebase origin main` | Brings in new commits and replays yours on top | When a push is rejected, or on a second machine |
| `git log --oneline` | Lists commits, one per line | To see history, and to check whether today's work is committed |
| `git status -s -uall` | Short status (`M` modified, `??` untracked) and lists every file inside new folders (`-uall` = untracked all; plain status collapses a new folder to one line) | When a new folder's files do not show up |
| `git --no-pager diff <file>` | Shows the diff straight in the terminal, without the `:` pager that needs `q` | When the diff output gets cut off |
| `git diff --cached --name-only` | Lists only the names of files that are staged | Quick check that no `.env` or key is staged |
| `git rm --cached <file>` | Stops tracking a file but keeps it on disk (then `.gitignore` keeps it out) | A file was committed by mistake and should stay local. History still contains it |
| `Ctrl+C` (when the prompt shows `>>`) | Leaves PowerShell's "waiting for more input" mode (an unclosed quote or bracket) | When a pasted command leaves you stuck on `>>` |
| `git diff --staged --stat` | Lists the staged files with line counts (`--stat` = summary, not every line) | Quick check that exactly the intended files are staged |
| `git restore results/` | Brings back every tracked file under `results/` that was deleted or edited (untracked files are not touched) | A cleanup line pasted twice deleted committed run folders on the VM |
| `cd ~/groundwork && sudo rm -rf results/<run folders> && git restore results/leaderboard.md && git pull` (VM) | Deletes VM copies of runs already committed from the laptop (`sudo`: the container wrote them as root), then pulls | After committing VM results on the laptop |

## SSH and the Oracle VM (PowerShell on the laptop; the VM runs Ubuntu 24.04)
| Command | What it does | When to use it |
| --- | --- | --- |
| `New-Item -ItemType Directory -Force $HOME\.ssh` | Makes the `.ssh` folder (`-Force` = no error if it exists) | Before the first `ssh-keygen`, if it fails with "No such file or directory" |
| `ssh-keygen -t ed25519 -f $HOME\.ssh\oracle_groundwork` | Makes a key pair: private file (stays on the laptop) and `.pub` (goes to Oracle). `-t` = key type, `-f` = file path | Once per server. Never re-run on the same path: it overwrites the key |
| `Get-Content $HOME\.ssh\oracle_groundwork.pub` | Prints the public key (one line) | To paste it into the Oracle "Add SSH keys" box |
| `ssh -i $HOME\.ssh\oracle_groundwork ubuntu@<ip>` | Logs in to the VM. `-i` = which private key, `ubuntu` = login user, `<ip>` = VM public IP | Every time you work on the VM |
| `free -h` (on the VM) | Shows memory in human-readable units (`-h`) | To check the VM size (about 23 Gi) |
| `df -h /` (on the VM) | Shows disk size and use of the main disk | To check the 150 GB boot volume (shows 145G) |
| `exit` (on the VM) | Leaves the VM, back to the laptop prompt | When done |
| `yes` (at "Are you sure you want to continue connecting?") | Trusts the VM's host key and saves it in `known_hosts` | First SSH login only; if it appears again later, the VM changed or something is wrong |
| `scp -i $HOME\.ssh\oracle_groundwork <local file> ubuntu@<ip>:<remote path>` | Copies a file laptop -> VM over SSH | Sending the Kaggle token to the VM |
| `scp -i $HOME\.ssh\oracle_groundwork -r "ubuntu@<ip>:~/groundwork/results/<run folder>" results/` | Copies a folder VM -> laptop (`-r` = whole folder; `*` works inside the quotes) | After every eval run on the VM. Run it on the LAPTOP (prompt `PS C:\...>`), never on the VM |
| `scp -i ... -r "ubuntu@<ip>:<path1>" "ubuntu@<ip>:<path2>" results/` | Copies several remote folders in one go; EVERY remote path needs the real IP | Two run folders at once. Error `hostname contains invalid characters` = a `<ip>` placeholder was left in one path |
| `date; <command>` (VM) | Prints the current time, then runs the command (`;` = one after another) | Measuring progress per minute, e.g. twice 5 min apart around the index-progress query |
| `ssh ... ubuntu@<ip> "mkdir -p ~/.kaggle && chmod 700 ~/.kaggle"` | Runs one command on the VM without opening a shell | Quick one-off setup |
| `chmod 600 <file>` / `chmod 700 <dir>` (VM) | Makes a file/folder readable only by you | Secrets such as the Kaggle token or infra/.env |
| `sudo reboot` (VM) | Restarts the VM; Postgres comes back by itself (`restart: unless-stopped`) | When the login banner says "System restart required". After it, warm the cache before timing |
| `sudo rm -rf results/<run folder>` (VM) | Deletes a folder the container wrote as root | VM cleanup after the run is committed from the laptop |
| `git -C ~/groundwork pull` (VM) | Brings the newest code to the VM (`-C` = run git in that folder) | After every push from the laptop. The VM never commits |
| `git restore results/leaderboard.md` (VM) | Throws away the VM's local edit of a tracked file | Before `git pull` when pull says "local changes would be overwritten" |
| `until <check>; do sleep 30; done; <then>` (VM) | Repeats a check every 30 s, then runs the next command | Waiting for a long background job, e.g. grep the final log line |
| `watch -n 60 'docker logs gw-r4b 2>&1 \| grep -E "rerank of\|questions\|saved\|recall@10=\|Traceback" \| tail -8'` (VM) | Re-runs the command every 60 s full screen (Ctrl+C to leave); `grep -E "a\|b"` keeps lines matching any word; `tail -8` keeps the newest lines on a short screen | Watching a long job without retyping. A short panel cuts lines off: `tail` fixes it |
| Prompt check: `ubuntu@groundwork-vm:~$` = VM, `PS C:\...>` = laptop | scp run on the VM fails with `Identity file /home/ubuntu.sshoracle_groundwork not accessible` + `Permission denied (publickey)` | Before scp: run it on the machine that RECEIVES the files; `exit` first if on the VM |
| `ssh -i $HOME\.ssh\oracle_groundwork -N -o ServerAliveInterval=30 -L 8010:127.0.0.1:8000 ubuntu@<ip>` | SSH tunnel: laptop port 8010 -> the VM's 127.0.0.1:8000 (the API) through the encrypted link. `-N` = no remote shell, `-L local:host:remote` = forward a port, `ServerAliveInterval=30` = a keep-alive every 30 s so an idle tunnel is not dropped | Every frontend dev session. Silent window = working; leave it open. `bind ... Address already in use` = port taken (use 8011 + `BACKEND_URL` in frontend/.env.local) |
| Deploy from a VM shell: run only the part inside the quotes (`cd ~/groundwork && git pull && ...`); on the VM write `$(...)`, not `\$(...)` | The quoted `ssh ... "cmd"` form is for the laptop; run on the VM it SSHes into itself with a key that only exists on the laptop (`Identity file ... not accessible`, `Permission denied (publickey)`) | Check the prompt first |
| Code must be pushed before the VM pulls | `git pull` on the VM only gets what is on GitHub | Order: laptop commit + push, then VM pull + rebuild |


## Docker and Docker Compose (on the VM)
| Command | What it does | When to use it |
| --- | --- | --- |
| `docker run hello-world` | Pulls a tiny image and runs it once | Check Docker works after install |
| `docker run --rm -v ~/groundwork:/app -w /app python:3.12-slim sh -c "..."` | Throwaway container: `--rm` deletes it after, `-v host:container` shares a folder, `-w` sets the working folder | Running project scripts on the VM without installing Python there |
| `... --network host --env-file infra/.env ...` | Container uses the VM's network (reaches Postgres on 127.0.0.1) and gets POSTGRES_PASSWORD from the file | Any script that talks to the database |
| `docker run -d --name gw-load ...` | Runs in the background (`-d`) with a name; survives SSH drops | Jobs longer than a few minutes (loading, index builds) |
| `docker logs -f gw-load` / `docker logs gw-load \| tail -3` | Follow the output live (Ctrl+C only stops watching) / print the last lines once | Checking a background job |
| `docker logs --tail 2 gw-load-src` | Prints only the last 2 log lines of a container | A quick "is it done?" check; an HNSW build prints its line only at the end |
| Text in `( )` after a command | Explanations are not part of the command: bash reads `(` as syntax and fails with `syntax error near unexpected token '('` | Copy only what is inside the code block |
| `docker ps` / `docker ps --filter name=gw-index` | Lists running containers and their status | Is it still running? Is the db `healthy`? |
| `docker rm gw-load` | Removes a finished container so the name can be reused | After a `-d` job ends |
| `docker stats --no-stream groundwork-db` | One snapshot of CPU, memory and disk I/O | Is a long job working or stuck? |
| `cd ~/groundwork/infra && docker compose up -d` | Starts (or recreates after a config change) the services in docker-compose.yml; data stays in the volume | First start, and after editing the compose file |
| `docker exec groundwork-db df -h /dev/shm` | Runs a command inside a running container | Check the shared-memory size (10G) |
| `pip install -q kaggle==2.2.5 six` (inside a container) | Pinned Kaggle CLI plus its missing dependency | The newest kaggle release crashed with `No module named 'six'` |
| `cd ~/groundwork/infra && docker compose build db` | Builds our own image from `infra/db/Dockerfile` (the `build:` line) and tags it with the `image:` name | After editing the Dockerfile (e.g. adding pg_search) |
| `docker compose up -d db && docker compose ps` | Recreates only the db container on the new image; the data volume is kept | After `docker compose build db` |
| `docker ps -a --filter name=gw-bm25` | Shows a container even after it stopped: `Up` = running, `Exited (0)` = finished OK, `Exited (1)` = failed | Is a background job done? |
| `docker rm <name>` fails "container is running" | You cannot remove a running container; with `&&` the next command is skipped too | Wait for `Exited`, then remove |
| `docker logs gw-r4 2>&1 \| grep recall` | `2>&1` sends stderr (where Python warnings and errors go) into the pipe too, so grep sees every line | grep on docker logs shows nothing or only warnings |
| `docker ps -a --filter name=gw-r4b && docker logs gw-r4b 2>&1 \| tail -30` | Status of one job (running or exited with code) + its last 30 lines, unfiltered | A filtered watch shows nothing new: check if it finished or crashed |
| `docker ps -q --filter ancestor=python:3.12-slim \| xargs -r docker stop` | Stops every running container made from the python image (`-q` = ids only, `xargs -r` = skip if none); the db container is untouched | Two jobs ran at once and spoiled timing; stop all and rerun one at a time |
| `-v ~/hf-cache:/root/.cache/huggingface` (in `docker run`) | Keeps Hugging Face model downloads on the VM disk, so the next container does not download again | Any job that loads a model (encoder, reranker) |
| A name conflict: `container name "/gw-r4b" is already in use` | A container with that name exists (running or exited) | `docker rm <name>` after it has exited, or pick a new name |
| `cd ~/groundwork/infra && GIT_COMMIT=$(git rev-parse --short HEAD) docker compose up -d --build backend` | Builds the API image from `backend/Dockerfile` (`--build`), stamps it with the current commit (`$(...)` runs git and pastes its output), starts it in the background (`-d`) after the db is healthy | After every `git pull` that changed backend code |
| `docker compose logs -f backend` / `docker compose logs --tail 30 backend` | Live API logs (Ctrl+C stops watching) / the last 30 lines | Startup check (`Application startup complete`), or when a request fails |
| `docker compose ps` | Lists this compose file's services, their state and health | Is the API up? |
| `docker compose restart backend` | Restarts the API container without rebuilding | After changing ../.env (keys) |

## The API (Day 5; on the VM unless marked)
| Command | What it does | When to use it |
| --- | --- | --- |
| `scp -i <ORACLE_SSH_KEY_PATH> .env ubuntu@<ORACLE_VM_IP>:~/groundwork/.env` (laptop PowerShell, from the repo folder; the two values are in .env) | Copies the laptop's git-ignored .env (API keys) to the VM over SSH; it is never committed | Once, and after a key changes |
| `curl -s localhost:8000/api/health` | Asks the API whether it can reach Postgres: `{"status":"ok"}` | First check after a start |
| `curl -s -i localhost:8000/api/health` | `-i` also prints the status line and headers (`HTTP/1.1 200 OK`, `content-length`) | The body looks empty: the headers prove what the server sent |
| `curl: (56) Recv failure: Connection reset by peer` right after `up -d` | The container is `Started` but the app is still loading (encoder, Langfuse, DB pool); Docker's port forwarder resets the connection | Wait for `Application startup complete` in the logs, check health, then send requests |
| `cd ~/groundwork && git pull && cd infra && GIT_COMMIT=$(git rev-parse --short HEAD) docker compose up -d --build backend` | Pull + rebuild + restart in one line; `&&` stops at the first failure; only the code layer rebuilds (under 1 s) | Every backend deploy |
| `<NAME>` in a command I give you | A placeholder: replace the whole `<...>` with the real value. PowerShell fails with `The '<' operator is reserved`, bash reads `<` as input from a file | Any command with angle brackets |
| `curl -N -X POST localhost:8000/api/ask -H 'Content-Type: application/json' -d '{"question": "..."}'` | `-N` turns off curl's output buffering so tokens show as they arrive; `-X POST` + `-H` + `-d` send the JSON question | Watching the stream live: `event: sources`, many `event: token`, then `event: done` |
| `timeout 1.5 curl -N -X POST localhost:8000/api/ask ...` | `timeout N` kills the command after N seconds: here curl hangs up mid-answer, like a user closing the tab | Testing the disconnect path: the trace must show `client disconnected` and every step ended |
| `curl -s localhost:8000/api/health; echo` | `; echo` prints a newline after the body, so the shell prompt does not draw over it | Any curl whose JSON reply looks empty |
| `curl -s -o /dev/null -w '%{http_code}
' -X POST localhost:8000/api/ask -H 'Content-Type: application/json' -d '{"question": ""}'` | `-o /dev/null` hides the body, `-w` prints only the HTTP status | Checking validation: an empty question must give 422 |
| `.\.venv\Scripts\python.exe -I -m pytest backend/tests -q` (laptop: blocked since 2026-11-29, Smart App Control stops litellm's native DLL) or the same `python -I -m pytest backend/tests -q` in a container with requirements-dev.txt | Runs the API tests (fake search + fake model: no database, no quota) | After changing API code |

## Postgres + pgvector (psql inside the db container)
| Command | What it does | When to use it |
| --- | --- | --- |
| `docker exec groundwork-db psql -U groundwork -c "\dt"` | Lists tables | After the first start: docs, chunks_fixed, chunks_source |
| `docker exec groundwork-db psql -U groundwork -c "SELECT phase, tuples_done FROM pg_stat_progress_create_index;"` | Progress of a running CREATE INDEX (0 rows = finished) | During an HNSW build |
| `docker exec groundwork-db psql -U groundwork -c "SELECT count(*), count(DISTINCT md5(text)) FROM chunks_fixed;"` | Counts rows and unique texts (md5 = text fingerprint) | Checking for duplicates |
| `python -I backend/groundwork/ingest/load_pg.py docs\|chunks\|index --strategy fixed [--ef-construction 200 --rebuild]` | Loads docs, loads Kaggle chunks, builds indexes (refuses to load twice) | Setting up a chunk table |
| `python -I backend/groundwork/retrieval/vector.py check --strategy fixed` | Re-embeds 20 stored chunks and compares with Kaggle's vectors (expect ~1.0) | After loading chunks |
| `python -I backend/groundwork/retrieval/vector.py search --strategy fixed "question"` | Shows the top 10 documents for one question | Quick manual test |
| `python -I evals/run_retrieval.py --run-id <id> --retriever vector-fixed[-exact] [--ef-search N] --hardware '<label>'` | Retrieval eval on the dev 100, saves a results folder | Every vector run (R1, R2) |
| `docker exec groundwork-db psql -U groundwork -d groundwork -c "..." -c "..."` | Runs several SQL statements in order (one `-c` each) | Smoke tests, e.g. the pg_search 1,000-doc index test |
| `... -c "SELECT extversion FROM pg_extension WHERE extname='pg_search'"` | Shows the installed extension version | After changing the db image |
| `python -I backend/groundwork/ingest/load_pg.py bm25 [--rebuild]` | Builds the BM25 index on docs (title + content, English stemming); 77 s on the VM | Once per database, before keyword/hybrid runs |
| `python -I backend/groundwork/retrieval/bm25_pg.py "question"` / `hybrid.py --strategy fixed "question"` | Top 10 docs by BM25 / by RRF hybrid (shows bm25 and vector ranks) | Quick manual test |
| `python -I evals/run_retrieval.py --run-id <id> --retriever bm25-pg\|hybrid-fixed\|hybrid-source [--depth 50] --hardware '<label>'` | Retrieval eval of Postgres BM25 or the RRF hybrid on the dev 100 | R3 runs |

## Kaggle CLI (laptop venv; on the VM inside a container)
| Command | What it does | When to use it |
| --- | --- | --- |
| `.\.venv\Scripts\python.exe -I notebooks/kaggle_embed/prepare.py --user <user> --strategy fixed --limit 0` | Builds the code dataset and kernel folders with settings filled in | Before each embedding run |
| `.\.venv\Scripts\kaggle.exe datasets create -p data/kaggle_build/code` (later `datasets version -p ... -m "msg"`) | Uploads our chunker code as a Kaggle dataset | When chunk.py changes |
| `.\.venv\Scripts\kaggle.exe kernels push -p data/kaggle_build/kernel` | Uploads the notebook (then run it in the editor; the batch queue stalls) | Each embedding run |
| `.\.venv\Scripts\kaggle.exe datasets status <user>/groundwork-chunks-fixed` / `datasets files ...` | Is the output dataset ready, and which files it has | After the Kaggle run publishes |
| `kaggle datasets download <user>/groundwork-chunks-fixed -p /data/chunks-fixed --unzip` | Downloads and unzips the dataset (needs ~/.kaggle/access_token) | On the VM, before load_pg.py chunks |
| `.\.venv\Scripts\kaggle.exe kernels push -p data\kaggle_build\kernel --no-run` | Uploads the notebook as a new version without queuing a batch run | Every run: then Run All in the editor |
| Kaggle editor: View Active Events -> ... -> Stop Session | Cancels a starting or running editor session (the power button is greyed while starting) | Leaving a long GPU queue; never restart repeatedly, the queue position does not improve |
| `.\.venv\Scripts\kaggle.exe kernels pull <user>/groundwork-embed-source -p <dir>` | Downloads the notebook code exactly as pushed to Kaggle | To prove which code a run will use (compare with the repo, e.g. `cmp`) |
| `.\.venv\Scripts\kaggle.exe datasets list --mine` | Lists your own datasets with size and last update | Did a run publish its output? |
| `.\.venv\Scripts\kaggle.exe datasets download <user>/groundwork-chunks-source -f stats.json -p <dir>` | Downloads ONE file of a dataset (`-f`) | Read a run's stats without downloading 2.8 GB |
| `.\.venv\Scripts\kaggle.exe kernels status <user>/groundwork-embed-source` | Last status of the notebook; `ERROR` also appears when an idle editor session is shut down after the work finished | Check together with `datasets files`; the dataset is the real proof |
| Kaggle editor: `Failed to save draft` / `Failed to fetch` | The browser could not autosave the code (network blip); the run on Kaggle's server continues | Ignore; check the Output size and session timer instead |
| Kaggle editor: Output (N MiB) in the right panel, refresh arrow on the `/kaggle/working` row | Size of the files the run has written so far; it only grows while the job writes | Proof a run is alive when the console stops updating |

## Google Colab (browser; backup GPU for embedding runs)
| Command / action | What it does | When to use it |
| --- | --- | --- |
| colab.research.google.com -> Upload notebook | Opens a local `.ipynb` (e.g. notebooks/colab_embed/groundwork_embed_source.ipynb) in Colab | Kaggle GPU queue stuck |
| Runtime -> Change runtime type -> T4 GPU, then Connect | Gets a free T4 GPU machine (2 CPU cores, 12 GB RAM) | Before running any cell |
| Key icon (Secrets) -> Add new secret `KAGGLE_API_TOKEN`, Notebook access ON | Gives the notebook your token without typing it into code; the name is case-sensitive | Once per notebook |
| `!ls -la /content/gw/data/kaggle_out/source` (in a cell) | Checks the run output is still on the Colab machine's disk | Before uploading; `No such file or directory` = the runtime was recycled and the files are gone |
| "Cannot connect to GPU backend" dialog | Daily free GPU limit reached; never pick "Connect without GPU" for embedding | Wait (often 12-24 h) or use Kaggle |

## Node, npm and the frontend (Day 6; laptop PowerShell, inside `frontend/`)
| Command | What it does | When to use it |
| --- | --- | --- |
| `cd frontend; npm install` | Reads package.json and package-lock.json and downloads the exact versions into node_modules/ (git-ignored). "found 0 vulnerabilities" = done | Once, and after package.json changes or a fresh clone |
| `npm run dev` | Starts the Next.js dev server (reloads on every file save); prints `Local: http://localhost:3000` and `Ready` | Working on the UI (tunnel must be open for the API) |
| http://localhost:3000 (not 127.0.0.1) | The app. Next 16 blocks its dev scripts for 127.0.0.1, so the page would load but not work | Every time |
| `npm test` | Runs the frontend logic tests (SSE parser, citations) with Node's built-in test runner: expect `pass 10` | After changing anything in frontend/lib |
| `npx tsc --noEmit` | Type-checks all TypeScript without writing files (`--noEmit`) | Before committing frontend code |
| `npm run build` | Production build (what Vercel runs); fails on type errors | Before a deploy |
| `npx next telemetry disable` | Turns off Next.js anonymous usage stats for good | Once |
| `Port 3000 is in use by process <PID>` / `Another next dev server is already running` | An older dev server is still running from this folder | Use it, or stop it: `taskkill /PID <PID> /F` after checking the PID is an old Next server |
| Badge "API offline" / log `ECONNREFUSED 127.0.0.1:8010` | The SSH tunnel is not running (closed or dropped) | Restart the tunnel command; keep its window open |
| F12 -> Network -> `ask` -> EventStream | Shows each SSE event (sources, token..., done) as it arrives | Debugging the stream |
| `ERR_CONNECTION_REFUSED` on localhost:3000 | Nothing is listening yet: the dev server is still starting or has stopped | Wait for `Ready`, or start `npm run dev` |

## Project scripts (PowerShell on the laptop, from the repo folder)
| Command | What it does | When to use it |
| --- | --- | --- |
| `$env:PYTHONPATH="backend"` | Lets Python find the `groundwork` package in `backend/` (this shell only) | Before running a script that imports `groundwork` directly; fixes `ModuleNotFoundError: groundwork` |
| `.\.venv\Scripts\python.exe -I backend/groundwork/ingest/build_fts.py` | Builds the keyword index `data/index/keyword.sqlite` from all 511,962 docs (~10 min) | Once, or after deleting the index |
| `.\.venv\Scripts\python.exe evals/run_retrieval.py --run-id R0-bm25-retrieval --retriever keyword` | Scores retrieval only (recall@k, latency) on the 100-question dev slice; saves a new results/ folder | Each retrieval change |
| `.\.venv\Scripts\python.exe evals/run_answers.py --run-id R0-bm25` | Retrieve, answer, judge on the dev slice; saves metrics, per-question rows and submission.jsonl | Each answer-quality run |
| `.\.venv\Scripts\python.exe evals/run_answers.py --resume results/<run folder>` | Continues a run that a daily rate limit stopped (exit code 2) | The day after a run stops |
| `.\.venv\Scripts\python.exe -I evals\run_answers.py --run-id probe --limit 2 --results-dir $env:TEMP\gw-probe` | Runs only the first 2 questions end to end and saves to a temp folder, so `results/` stays clean | To test the pipeline cheaply (about 11 judge calls, 3 to 4 minutes) |
| `Get-Content <output file> -Tail 3` | Shows the last 3 lines of a file | To check progress of a long run: the number before `/100` is questions done || `python -I backend/groundwork/retrieval/rerank.py search "<question>" --model bge-reranker-v2-m3-int8` (VM container) | Hybrid top 50 -> reranker -> prints top 10 with score and old RRF rank, plus ms per stage | Eyeball what the reranker changes for one question |
| `python -I backend/groundwork/retrieval/rerank.py bench --model <name> --candidates 50 \| tail -1` (VM container) | Times only the rerank step on 10 held-out (non-dev) questions; prints median/max ms and pair lengths | Speed test of a reranker before a full eval; run alone (no other job) |
| `python -I backend/groundwork/retrieval/export_reranker.py` (VM, throwaway container with torch CPU + requirements-export.txt) | One-time export of bge-reranker-v2-m3 to ONNX in data/models/, fails if ONNX vs PyTorch scores differ > 1e-3 | Only if data/models/bge-reranker-v2-m3 is missing |
| `python -I backend/groundwork/retrieval/quantize_reranker.py --model ms-marco-MiniLM-L6-v2` (VM container, needs onnx==1.23.2) | Writes the int8 copy to data/models/<name>-int8/ and prints matmul counts, size and fp32 vs int8 scores | Before using a `<name>-int8` reranker |
| `python -I evals/run_retrieval.py --run-id R4-rerank-<model>-c<N>-retrieval --retriever hybrid-fixed-rerank --rerank-model <model> --candidates <N> --hardware 'Oracle VM A1.Flex 4 OCPU (ARM)'` (VM container) | Dev-100 reranker eval: recall@k, and p50/p95 for each stage (retrieve, passages, rerank) | Each reranker setting |
| `.\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0,'evals'); from pathlib import Path; import run_retrieval as r; r.write_leaderboard(Path('results'))"` | Rebuilds results/leaderboard.md from every run folder | After copying new run folders to the laptop |
