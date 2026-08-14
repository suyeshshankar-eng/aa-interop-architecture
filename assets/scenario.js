/* ==========================================================================
   scenario.js — playback controls shared by the animated pages (1–4).

   Each page is ONE CSS timeline: every arrow, dot, label, glow and caption
   carries @keyframes on a shared clock, held at `animation-play-state:
   paused` until `body.playing` is set. So playback is just that class,
   plus a rewind trick for restarting.

     Animate — rewind to zero and run
     Pause   — freeze in place (button toggles to Resume)
     Stop    — halt and rewind to the empty starting frame

   The clock length is stamped by the builder as
   <body data-duration-ms="…">, matching `duration_s` in the scenario JSON.
   ========================================================================== */
(function () {
  var body = document.body;
  var playBtn = document.getElementById('playBtn');
  var pauseBtn = document.getElementById('pauseBtn');
  var stopBtn = document.getElementById('stopBtn');
  if (!playBtn) return;

  var state = 'idle';   // idle | playing | paused
  var timer = null;     // fires when the clock runs out
  var remaining = 0;    // ms left on the clock
  var startedAt = 0;

  function animatedEls() {
    return document.querySelectorAll('.arrow, .arrow-head, .dot, .edge-label, .caption, .hl-node');
  }

  function durationMs() {
    return parseInt(body.getAttribute('data-duration-ms'), 10) || 0;
  }

  /* Dropping and restoring the animation property restarts every keyframe
     from 0%. Reading offsetHeight in between forces the reflow that makes
     the browser treat it as a new animation rather than a no-op. */
  function rewind() {
    var els = animatedEls();
    body.classList.remove('playing');
    els.forEach(function (el) { el.style.animation = 'none'; });
    void body.offsetHeight;
    els.forEach(function (el) { el.style.animation = ''; });
  }

  function setState(next) {
    state = next;
    pauseBtn.disabled = (state === 'idle');
    stopBtn.disabled = (state === 'idle');
    pauseBtn.textContent = (state === 'paused') ? '▶ Resume' : '⏸ Pause';
  }

  function runClock(ms) {
    clearTimeout(timer);
    startedAt = Date.now();
    remaining = ms;
    timer = setTimeout(function () { setState('idle'); }, ms);
  }

  function play() {
    rewind();                 // clears any running animations, paused at 0%
    void body.offsetHeight;   // flush that reset before un-pausing, so the
                              // run starts from the empty frame every time
    body.classList.add('playing');
    setState('playing');
    runClock(durationMs());
  }

  function togglePause() {
    if (state === 'playing') {
      body.classList.remove('playing');
      clearTimeout(timer);
      remaining -= (Date.now() - startedAt);
      setState('paused');
    } else if (state === 'paused') {
      body.classList.add('playing');
      setState('playing');
      runClock(Math.max(remaining, 0));
    }
  }

  function stop() {
    clearTimeout(timer);
    rewind();
    setState('idle');
  }

  playBtn.addEventListener('click', play);
  pauseBtn.addEventListener('click', togglePause);
  stopBtn.addEventListener('click', stop);
  setState('idle');
}());
