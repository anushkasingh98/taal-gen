# Deploy TaalGen with Docker Compose

The same Compose service runs locally and on a Google Compute Engine VM. It includes FastAPI, ffmpeg and the CPU version of whisper.cpp. Wispr Flow runs on the dancer’s computer and types into the browser. When someone selects **Record with Whisper**, the TaalGen host receives and transcribes that clip.

## Run locally

From the repository root, with Docker Engine and the Compose plugin running:

```sh
mkdir -p .models
docker compose up --build --detach --wait
docker compose ps
```

Open [TaalGen](http://127.0.0.1:8080/). Set `TAALGEN_PORT` before starting Compose if 8080 is occupied. To test, submit `धा धिन धिन dhinn` and check the four bol cards. Use `docker compose logs app` to inspect startup errors.

For local Whisper, place `ggml-large-v3-turbo-q5_0.bin` in `.models/` on the Docker host. The app also recognises an existing `ggml-small.bin`. If you already have either model from the native setup, Compose can use it immediately. For a fresh host, download the model once:

```sh
mkdir -p .models
curl --fail --location --retry 3 \
  https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo-q5_0.bin \
  --output .models/ggml-large-v3-turbo-q5_0.bin.part &&
  mv .models/ggml-large-v3-turbo-q5_0.bin.part .models/ggml-large-v3-turbo-q5_0.bin
docker compose restart app
```

Select **Record with Whisper**, allow microphone access, and stop after a short Hindi phrase. The result should appear in the editable field. Model files are mounted read-only. Calibration starts with a new database in the named `calibration` volume. To stop the service and retain that data, run `docker compose down`. The volume survives container replacement on the same VM and disk. Back up the volume before retiring the VM; `docker compose down -v` deletes it.

## Enable ElevenLabs in Compose

Add `ELEVENLABS_API_KEY=your_key_here` to the gitignored `.env` beside `compose.yaml` on the machine running Compose, or set it in the shell that starts Compose. The value passes to the container at runtime. If the key is in your shell environment, pass it through when invoking Compose with sudo (for example, `sudo --preserve-env=ELEVENLABS_API_KEY docker compose up --build --detach --wait`).

Run `docker compose up --build --detach --wait` to rebuild and apply the setting. Reload the page and use **Record with ElevenLabs** to select Scribe v3 for Hindi. For calibration, **Whisper + ElevenLabs (same clip)** runs both providers. The key stays out of the image and deployment bundle.

## Run privately on Google Compute Engine

1. In a billing-enabled Google Cloud project, enable the Compute Engine API and create a Debian 12 VM with SSH access. A starting configuration for a single-user CPU pilot is `e2-standard-4` with a 30 GB persistent boot disk. VM and disk usage incur Google Cloud charges. [Create a Linux VM](https://docs.cloud.google.com/compute/docs/create-linux-vm-instance)
2. On the VM, install Docker Engine and the Compose plugin using Docker’s Debian instructions. Verify with `sudo docker compose version`. [Install Docker on Debian](https://docs.docker.com/engine/install/debian/)
3. Put the project on the VM. For a workspace with uncommitted code, run the following on your own computer from the repository root. Substitute your Google Cloud project, VM name and zone.

   ```sh
   export TAALGEN_PROJECT='your-project-id'
   export TAALGEN_VM='your-vm-name'
   export TAALGEN_ZONE='your-zone'
   python3 scripts/prepare_deployment.py gcp ../taalgen-gcp
   tar -czf /tmp/taalgen-deploy.tar.gz -C ../taalgen-gcp .
   gcloud compute scp /tmp/taalgen-deploy.tar.gz "$TAALGEN_VM:~/" \
     --project="$TAALGEN_PROJECT" --zone="$TAALGEN_ZONE"
   gcloud compute ssh "$TAALGEN_VM" --project="$TAALGEN_PROJECT" --zone="$TAALGEN_ZONE"
   ```

4. In the VM shell, start the service. To enable the Whisper recorder, run the model download above from `~/taalgen` and use `sudo docker compose restart app`.

   ```sh
   mkdir -p ~/taalgen
   cd ~/taalgen
   tar -xzf ~/taalgen-deploy.tar.gz
   mkdir -p .models
   sudo docker compose up --build --detach --wait
   curl -fsS http://127.0.0.1:8080/calibration/report
   ```

5. In a terminal on your own computer with the same three variables set, open an SSH tunnel. Keep it running while using the app.

   ```sh
   gcloud compute ssh "$TAALGEN_VM" --project="$TAALGEN_PROJECT" --zone="$TAALGEN_ZONE" \
     -- -N -L 127.0.0.1:8766:127.0.0.1:8080
   ```

   Open [the tunneled app](http://127.0.0.1:8766/) on your computer. The browser sees a localhost origin for microphone capture. Compose binds to the VM’s loopback interface, so this setup only needs SSH access. For a public domain, place an authenticated HTTPS reverse proxy in front of the loopback service; calibration reports contain participant data.

To update, prepare a fresh source directory, then repeat the source transfer and extraction in the same VM directory, then run `sudo docker compose up --build --detach --wait`. The model directory and named volume carry forward.

## Vercel

For an HTTPS review preview on Vercel, follow the [manual Vercel deployment guide](vercel.md). It covers the Container preset, port configuration, optional Whisper model and calibration storage limits.
