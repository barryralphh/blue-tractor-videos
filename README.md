# blue-tractor-videos

Original Russian kids' rhymes about a friendly blue tractor, animated with shapes (Python/PIL + ffmpeg), voiced with Silero TTS (open source, CPU only), rendered free on GitHub Actions.

Videos: `song` (Синий трактор, a rhyming song) and `count` (counting 1-10 with farm friends). Each comes as `lyrics` (Russian text burned in) and `clean` (no captions).

Run: Actions -> build-blue-tractor -> Run workflow. MP4s land in the Releases tab.

Edit lyrics in `engine/content.py`. Pipeline: `engine/audio.py` (TTS + timeline + backing music) then `engine/render.py` (frames -> mp4).

Note: Silero voice models are released under a non-commercial licence. Fine for personal use.
