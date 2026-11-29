# Deploy TaalGen to Vercel yourself

Use this path for an HTTPS dictation and bol-review preview. Wispr Flow runs on the dancer’s device. A build option adds the local Whisper model to the server image. For human calibration trials, use the [GCP Compose deployment](deployment.md), which provides persistent storage for SQLite and the generated report. This Vercel bundle has no durable calibration store; saving a trial can fail or its data can disappear as instances change.

## 1. Prepare the source bundle locally

From the repository root, run the preparation script with a **new directory** as its destination. It copies the runtime source, reference data, locked dependencies and a Vercel-specific Dockerfile. Local credentials, model files, recordings and calibration data stay out of the bundle.

```sh
python3 scripts/prepare_deployment.py vercel ../taalgen-vercel
```

To enable **Record with Whisper**, use the following command instead for a fresh bundle. During the eventual image build, it downloads the quantized multilingual model (about 550 MiB) and verifies its SHA-256 checksum. Without this option, use direct Wispr dictation or type into the field.

```sh
python3 scripts/prepare_deployment.py vercel ../taalgen-vercel --with-whisper
```

## 2. Link the Vercel project and set its port

Use a current Vercel CLI, sign in, then link the **prepared directory** to your intended team and project. Linking writes project metadata into that directory.

```sh
cd ../taalgen-vercel
vercel login
vercel link
```

In the project’s **Settings → Environment Variables**, set **PORT** to **8000** for both Preview and Production. TaalGen’s Uvicorn process listens on 8000. The bundle’s `Dockerfile.vercel` selects the Container preset; Vercel builds one image and receives HTTP requests on the configured port. Check that the Container runtime is available for your project. [Vercel Container Runtime](https://vercel.com/docs/functions/runtimes/container)

## 3. Deploy a preview when ready

Run this command yourself from the linked directory:

```sh
vercel deploy
```

Open the preview URL. Submit `धा धिन धिन dhinn` and confirm that the fourth bol has correction options. If the image includes Whisper, allow microphone access on the HTTPS preview, record a short Hindi phrase, and check that the transcript appears. Vercel applies function request-size, memory and duration limits. A platform-level 413 or timeout can occur before TaalGen returns its own recording error. [Vercel Functions limits](https://vercel.com/docs/functions/limitations)

## 4. Publish when ready

After checking the preview and Production port setting, run the following from the same directory:

```sh
vercel deploy --prod
```

For a later release, prepare a fresh bundle from the updated workspace and link it to the **same** Vercel project before deploying. Keep the production URL from the CLI output for your browser or phone.
