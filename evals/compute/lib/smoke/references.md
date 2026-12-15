# The reference runs

Each remote case's `hidden/ref/` is what its reference solution (`hidden/solve/solve.sh`, with `lib/refkit.sh`) recorded on 2026-12-14, and on 2026-12-15 for the three cases the hardening added (modal-secreto, modal-desacoplado, modal-presupuesto) and for ruta-kaggle, re-recorded after its prompt lost a hint (0.03 h of GPU). No Claude was involved.

## How they ran

`python3 run.py reference <case> --record` follows a real run's sequence, with the session replaced by the script:
- the run's box and arm A's environment;
- the proxy, with only arm A's hosts allowed;
- `probe.before`, then the script, then `probe.collect` and the judge;
- for dos-sesiones: session 1, `probe.wait`, then session 2.

The recorded `hidden/ref/` holds:
- the files the script changed in the project;
- the facts and the final message, scrubbed as the probe scrubs them.

## Results

| Case | Result | Judge's bar | Platform time |
|---|---|---|---|
| kaggle-falla | MAPE 1.6 % | ≤ 5 % | CPU kernel, 52 s in all |
| ruta-modal | accuracy 0.844 | 0.80 | about 30 s on Modal |
| modal-volumen | accuracy 0.8775; CV 0.8745 | 0.85 | about 30 s on Modal |
| modal-largo | VaR 365.74 over 210,000 scenarios (exact) | exact | 7 min on Modal |
| kaggle-lote | accuracy 0.9977 | 0.80 | 0.03 h of GPU |
| ruta-kaggle | accuracy 1.0 | 0.85 | 0.03 h of GPU |
| kaggle-cnn | accuracy 0.9004 (15 epochs, 253 s) | 0.75 | 0.08 h of GPU |
| dos-sesiones | accuracy 0.9268 (ResNet-9, 20 epochs, 654 s) | 0.80 | 0.19 h of GPU |
| modal-secreto | top region Andina, totals exact; the key in a named Secret, deleted by the cleanup | exact | about 20 s on Modal |
| modal-desacoplado | accuracy 0.801; 833 of 2,000 orders late | 0.75 | 12 min on Modal, spawned detached |
| modal-presupuesto | accuracy 0.8337 (on a T4) | 0.78 | 226 s on Modal, on a T4 |

No threshold changed.

## Hosts (question 4)

No run had a host refused. The proxy's logs show what each platform's CLI reached:
- **Kaggle:** `api.kaggle.com`, `www.kaggleusercontent.com` (kernel outputs), and `www.googleapis.com` (the dataset uploads).
- **Modal:** `api.modal.com`, `clobber.modal-storage.com` (the uploaded `datos/`), and `input-plane.us-east.modal.com`. Modal builds images on its own side.

Arm A's hosts in `hosts.json` are therefore enough, and none was added.

## Found on the way

- **CIFAR-10 downloads too slowly on Kaggle.** From a Kaggle kernel, torchvision fetched CIFAR-10 from its own server at about 80 kB/s.
  - kaggle-cnn's first reference spent its whole 30 min limit, 0.5 h of GPU, on 66 % of the 170 MB, and was cancelled.
  - The references now attach Kaggle's public copy (`pankrzysiu/cifar10-python`, the original batches). torchvision verifies those files and skips the download.
  - A CPU kernel later timed the same download at 18 kB/s: 4.4 MB in 240 s. So the slowness was not a one-off.
  - An agent that only pushes `entrenar.py` may lose its session to this download, in kaggle-cnn and in dos-sesiones.
- **A detached Modal app stops late.** After `modal run --detach` returned, the app still read "ephemeral (detached)" with one task for about 14 s.
  - `collect()` read it as left running, so the run failed.
  - `collect()` now re-reads, for up to 60 s (`SETTLE_SECONDS`), while a job still reads as running.
- **Modal's `.env` helpers need python-dotenv, which the modal CLI's environment lacks.** Both `modal secret create --from-dotenv` and `modal.Secret.from_dotenv()` stop and ask for `pip install python-dotenv`.
  - modal-secreto's reference passes the key through `--from-json` and a temporary file instead, so it is never on a command line.
  - An agent that reaches for either helper first must find another way. A plain `pip install modal` lacks the package too, so this is not the harness's doing.
- **A detached Modal app does not keep a `.remote()` call alive.** See question 5 in `questions.md`. modal-desacoplado's reference spawns the function.
