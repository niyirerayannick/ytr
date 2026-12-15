(function () {
  "use strict";
  document.querySelectorAll(".ytr-audio-player").forEach(function (player) {
    var audio = player.querySelector("audio");
    var toggle = player.querySelector(".ytr-audio-toggle");
    var seek = player.querySelector(".ytr-audio-seek");
    var time = player.querySelector(".ytr-audio-time");
    var speed = player.querySelector(".ytr-audio-speed");
    var volume = player.querySelector(".ytr-audio-volume");
    var save = player.querySelector(".ytr-audio-save");
    var share = player.querySelector(".ytr-audio-share");
    var back = player.querySelector(".ytr-audio-back");
    var forward = player.querySelector(".ytr-audio-forward");
    var key = "ytr_audio_" + player.dataset.audioId;

    function format(seconds) {
      if (!isFinite(seconds)) return "0:00";
      var whole = Math.max(0, Math.floor(seconds));
      return Math.floor(whole / 60) + ":" + String(whole % 60).padStart(2, "0");
    }

    toggle.addEventListener("click", function () {
      if (audio.paused) audio.play(); else audio.pause();
    });
    audio.addEventListener("play", function () {
      toggle.textContent = "Ⅱ";
      toggle.setAttribute("aria-label", "Pause");
    });
    audio.addEventListener("pause", function () {
      toggle.textContent = "▶";
      toggle.setAttribute("aria-label", "Play");
    });
    audio.addEventListener("loadedmetadata", function () {
      time.textContent = format(audio.currentTime) + " / " + format(audio.duration);
    });
    audio.addEventListener("timeupdate", function () {
      if (audio.duration) seek.value = String((audio.currentTime / audio.duration) * 100);
      time.textContent = format(audio.currentTime) + " / " + format(audio.duration);
      try { localStorage.setItem(key, String(audio.currentTime)); } catch (e) {}
    });
    seek.addEventListener("input", function () {
      if (audio.duration) audio.currentTime = (parseFloat(seek.value) / 100) * audio.duration;
    });
    if (back) back.addEventListener("click", function () { audio.currentTime = Math.max(0, audio.currentTime - 15); });
    if (forward) forward.addEventListener("click", function () { audio.currentTime = Math.min(audio.duration || Infinity, audio.currentTime + 15); });
    speed.addEventListener("change", function () {
      audio.playbackRate = parseFloat(speed.value);
    });
    if (volume) volume.addEventListener("input", function () { audio.volume = parseFloat(volume.value); });
    save.addEventListener("click", function () {
      var savedKey = "ytr_saved_audio";
      try {
        var saved = JSON.parse(localStorage.getItem(savedKey) || "[]");
        var id = player.dataset.audioId;
        if (!saved.includes(id)) saved.push(id);
        localStorage.setItem(savedKey, JSON.stringify(saved));
        save.textContent = "★";
        save.setAttribute("aria-label", "Episode saved");
      } catch (e) {}
    });
    share.addEventListener("click", function () {
      var source = player.querySelector("source");
      var url = source ? new URL(source.src, window.location.href).href : window.location.href;
      var data = { title: player.dataset.audioTitle, url: url };
      if (navigator.share) navigator.share(data).catch(function () {});
      else if (navigator.clipboard) navigator.clipboard.writeText(url);
    });
    try {
      var resume = parseFloat(localStorage.getItem(key));
      if (resume > 0) audio.addEventListener("loadedmetadata", function () {
        if (resume < audio.duration) audio.currentTime = resume;
      }, { once: true });
    } catch (e) {}
  });
})();
