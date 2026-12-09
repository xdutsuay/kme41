# Producing a Short

- Start with the deliverable. Draft the script and storyboard while checking individual claims. Use the existing renderer, `.venv-video`, `.video-models`, and FFmpeg when available. Read the relevant part of README for commands.
- Give each new video a unique idea ID. Add it to the local queue and run `python3 shorts.py --idea <id> --date YYYY-MM-DD` to prepare that specific job. Use the printed brief path. For a revision, use the renderer's `--output` option to preserve prior exports.
- Verify claims against a few relevant source files, tests, or existing captures. Keep the featured project's checkout read-only for video work. Label footage, illustrations, experimental builds, and upcoming features according to the evidence.
- Use an existing build or a saved capture for live UI shots. For an ordinary Short, budget at most two minutes for optional capture. Use existing verified evidence and a labeled diagram when a live shot is slow or unavailable. Starting model servers, compiling the featured app, and debugging providers belong to requests that need a live demo.
- Render an initial complete cut as soon as the storyboard is ready. Review the export for legibility and sync. Deliver the MP4 and upload copy from the same job. Keep production data local.
- For an authorized upload, run `python3 upload.py --idea <id>` for the exact file and Studio copy. Check Studio for an existing draft or saved upload before retrying. After verification, record the video ID and observed visibility with `--record <video-id> --visibility <value>`.
- Check `PENDING_UPLOADS.md` for outstanding scheduled upload work.
